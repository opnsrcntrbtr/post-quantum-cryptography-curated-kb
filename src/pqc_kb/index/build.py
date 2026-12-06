"""Build SQLite (FTS5 + sqlite-vec) and Parquet indexes for the PQC knowledge base."""

from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
import struct
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, cast

import pyarrow as pa
import pyarrow.parquet as pq
from pydantic import BaseModel

from pqc_kb.loader import (
    ParsedEntry,
    load_claims,
    load_entries,
    load_graph,
    load_source_registry,
)
from pqc_kb.schemas import AtomicClaim, GraphEdge, SourceRegistryEntry

if TYPE_CHECKING:
    from fastembed import TextEmbedding


class EmbedderProtocol(Protocol):
    """Protocol for text embedding providers."""

    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return L2-normalized embeddings for each input text."""
        ...


class HashEmbedder:
    """Deterministic, zero-network normalized trigram + token hash embedder."""

    def __init__(self, dim: int = 384) -> None:
        if dim <= 0:
            raise ValueError("dim must be positive")
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed texts deterministically using signed hashed character trigrams and word tokens."""
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        normalized = text.lower().strip()
        if not normalized:
            return vec

        features: list[str] = []
        tokens = re.findall(r"[a-z0-9]+", normalized)
        for tok in tokens:
            features.append(f"w:{tok}")
        padded = f" {normalized} "
        if len(padded) >= 3:
            for i in range(len(padded) - 2):
                features.append(f"t:{padded[i : i + 3]}")
        else:
            features.append(f"t:{padded}")

        for feat in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            raw = int.from_bytes(digest, "little")
            idx = (raw >> 1) % self.dim
            sign = 1.0 if (raw & 1) == 0 else -1.0
            vec[idx] += sign

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0.0:
            vec = [v / norm for v in vec]
        return vec


class FastEmbedder:
    """Lazy-loading FastEmbed text embedder (`BAAI/bge-small-en-v1.5` by default)."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-small-en-v1.5",
        dim: int = 384,
    ) -> None:
        self.model_name = model_name
        self.dim = dim
        self._model: TextEmbedding | None = None

    def _get_model(self) -> TextEmbedding:
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(model_name=self.model_name)
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed texts using FastEmbed, loading the model lazily on first call."""
        if not texts:
            return []
        model = self._get_model()
        return [[float(x) for x in vec] for vec in model.embed(texts)]


class IndexBuildReport(BaseModel):
    """Summary returned by `build_index`."""

    sqlite_path: str
    parquet_dir: str
    entries_indexed: int
    claims_indexed: int
    edges_indexed: int
    vec_enabled: bool
    embedding_dim: int


def _pack_f32(vec: list[float]) -> bytes:
    return struct.pack(f"<{len(vec)}f", *vec)


def _unpack_f32(blob: bytes) -> list[float]:
    count = len(blob) // 4
    return list(struct.unpack(f"<{count}f", blob))


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _try_load_sqlite_vec(conn: sqlite3.Connection) -> bool:
    if not hasattr(conn, "enable_load_extension"):
        return False
    try:
        conn.enable_load_extension(True)
        import sqlite_vec

        sqlite_vec.load(conn)
        conn.enable_load_extension(False)
        return True
    except Exception:
        return False


def _create_sqlite_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE entries (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            domain TEXT NOT NULL,
            status TEXT NOT NULL,
            credibility_tier TEXT NOT NULL,
            credibility_score INTEGER NOT NULL,
            as_of TEXT NOT NULL,
            published_at TEXT NOT NULL,
            last_verified_at TEXT NOT NULL,
            supersedes_json TEXT NOT NULL,
            superseded_by TEXT,
            tags_json TEXT NOT NULL,
            sources_json TEXT NOT NULL,
            body TEXT NOT NULL
        );

        CREATE VIRTUAL TABLE entries_fts USING fts5(
            entry_id UNINDEXED,
            title,
            domain,
            tags,
            body
        );

        CREATE TABLE claims (
            claim_id TEXT PRIMARY KEY,
            entry_id TEXT NOT NULL,
            subject_entity TEXT NOT NULL,
            predicate TEXT NOT NULL,
            claim_text TEXT NOT NULL,
            quote_span TEXT NOT NULL,
            quote_verified INTEGER NOT NULL,
            source_url TEXT NOT NULL,
            source_sha256 TEXT,
            r2_key TEXT,
            credibility_tier TEXT NOT NULL,
            status TEXT NOT NULL,
            as_of TEXT NOT NULL
        );

        CREATE VIRTUAL TABLE claims_fts USING fts5(
            claim_id UNINDEXED,
            entry_id UNINDEXED,
            subject_entity,
            predicate,
            claim_text,
            quote_span
        );

        CREATE TABLE graph_edges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            target TEXT NOT NULL,
            relation TEXT NOT NULL,
            entry_id TEXT NOT NULL,
            as_of TEXT NOT NULL
        );
        """
    )


def _populate_sqlite(
    conn: sqlite3.Connection,
    entries: list[ParsedEntry],
    claims: list[AtomicClaim],
    edges: list[GraphEdge],
) -> None:
    for entry in entries:
        fm = entry.frontmatter
        supersedes_json = json.dumps(fm.supersedes)
        tags_json = json.dumps(fm.tags)
        sources_json = json.dumps([s.model_dump() for s in fm.sources])
        conn.execute(
            """
            INSERT INTO entries (
                id, title, domain, status, credibility_tier, credibility_score,
                as_of, published_at, last_verified_at, supersedes_json, superseded_by,
                tags_json, sources_json, body
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fm.id,
                fm.title,
                fm.domain,
                fm.status,
                fm.credibility_tier,
                fm.credibility_score,
                fm.as_of,
                fm.published_at,
                fm.last_verified_at,
                supersedes_json,
                fm.superseded_by,
                tags_json,
                sources_json,
                entry.body,
            ),
        )
        conn.execute(
            "INSERT INTO entries_fts (entry_id, title, domain, tags, body) VALUES (?, ?, ?, ?, ?)",
            (fm.id, fm.title, fm.domain, " ".join(fm.tags), entry.body),
        )

    for claim in claims:
        conn.execute(
            """
            INSERT INTO claims (
                claim_id, entry_id, subject_entity, predicate, claim_text, quote_span,
                quote_verified, source_url, source_sha256, r2_key,
                credibility_tier, status, as_of
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                claim.claim_id,
                claim.entry_id,
                claim.subject_entity,
                claim.predicate,
                claim.claim_text,
                claim.quote_span,
                1 if claim.quote_verified else 0,
                claim.source_url,
                claim.source_sha256,
                claim.r2_key,
                claim.credibility_tier,
                claim.status,
                claim.as_of,
            ),
        )
        conn.execute(
            """
            INSERT INTO claims_fts (
                claim_id, entry_id, subject_entity, predicate, claim_text, quote_span
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                claim.claim_id,
                claim.entry_id,
                claim.subject_entity,
                claim.predicate,
                claim.claim_text,
                claim.quote_span,
            ),
        )

    for edge in edges:
        conn.execute(
            """
            INSERT INTO graph_edges (source, target, relation, entry_id, as_of)
            VALUES (?, ?, ?, ?, ?)
            """,
            (edge.source, edge.target, edge.relation, edge.entry_id, edge.as_of),
        )


def _export_parquet(
    parquet_dir: Path,
    entries: list[ParsedEntry],
    claims: list[AtomicClaim],
    edges: list[GraphEdge],
    sources: list[SourceRegistryEntry],
) -> None:
    parquet_dir.mkdir(parents=True, exist_ok=True)
    pa_mod: Any = pa
    pq_mod: Any = pq

    entries_schema: Any = pa_mod.schema(
        [
            ("id", pa_mod.string()),
            ("title", pa_mod.string()),
            ("domain", pa_mod.string()),
            ("status", pa_mod.string()),
            ("credibility_tier", pa_mod.string()),
            ("credibility_score", pa_mod.int64()),
            ("as_of", pa_mod.string()),
            ("published_at", pa_mod.string()),
            ("last_verified_at", pa_mod.string()),
            ("supersedes", pa_mod.list_(pa_mod.string())),
            ("superseded_by", pa_mod.string()),
            ("tags", pa_mod.list_(pa_mod.string())),
            ("sources_json", pa_mod.string()),
            ("body", pa_mod.string()),
        ]
    )
    entries_rows = [
        {
            "id": e.frontmatter.id,
            "title": e.frontmatter.title,
            "domain": e.frontmatter.domain,
            "status": e.frontmatter.status,
            "credibility_tier": e.frontmatter.credibility_tier,
            "credibility_score": e.frontmatter.credibility_score,
            "as_of": e.frontmatter.as_of,
            "published_at": e.frontmatter.published_at,
            "last_verified_at": e.frontmatter.last_verified_at,
            "supersedes": e.frontmatter.supersedes,
            "superseded_by": e.frontmatter.superseded_by,
            "tags": e.frontmatter.tags,
            "sources_json": json.dumps([s.model_dump() for s in e.frontmatter.sources]),
            "body": e.body,
        }
        for e in entries
    ]
    pq_mod.write_table(
        pa_mod.Table.from_pylist(entries_rows, schema=entries_schema),
        parquet_dir / "entries.parquet",
    )

    claims_schema: Any = pa_mod.schema(
        [
            ("claim_id", pa_mod.string()),
            ("entry_id", pa_mod.string()),
            ("subject_entity", pa_mod.string()),
            ("predicate", pa_mod.string()),
            ("claim_text", pa_mod.string()),
            ("quote_span", pa_mod.string()),
            ("quote_verified", pa_mod.bool_()),
            ("source_url", pa_mod.string()),
            ("source_sha256", pa_mod.string()),
            ("r2_key", pa_mod.string()),
            ("credibility_tier", pa_mod.string()),
            ("status", pa_mod.string()),
            ("as_of", pa_mod.string()),
        ]
    )
    claims_rows = [c.model_dump() for c in claims]
    pq_mod.write_table(
        pa_mod.Table.from_pylist(claims_rows, schema=claims_schema),
        parquet_dir / "claims.parquet",
    )

    edges_schema: Any = pa_mod.schema(
        [
            ("source", pa_mod.string()),
            ("target", pa_mod.string()),
            ("relation", pa_mod.string()),
            ("entry_id", pa_mod.string()),
            ("as_of", pa_mod.string()),
        ]
    )
    edges_rows = [edge.model_dump() for edge in edges]
    pq_mod.write_table(
        pa_mod.Table.from_pylist(edges_rows, schema=edges_schema),
        parquet_dir / "graph_edges.parquet",
    )

    sources_schema: Any = pa_mod.schema(
        [
            ("id", pa_mod.string()),
            ("name", pa_mod.string()),
            ("tier", pa_mod.string()),
            ("domain", pa_mod.string()),
            ("adapter", pa_mod.string()),
            ("url", pa_mod.string()),
            ("enabled", pa_mod.bool_()),
            ("poll_cadence", pa_mod.string()),
            ("notes", pa_mod.string()),
        ]
    )
    sources_rows = [src.model_dump() for src in sources]
    pq_mod.write_table(
        pa_mod.Table.from_pylist(sources_rows, schema=sources_schema),
        parquet_dir / "sources.parquet",
    )


def build_index(
    root: Path,
    out_dir: Path,
    *,
    embedder: EmbedderProtocol | None = None,
    enable_embeddings: bool = True,
) -> IndexBuildReport:
    """Build SQLite (FTS5 + vector) and Parquet indexes from the curated KB."""
    entries = load_entries(root / "kb" / "entries")
    claims_path = root / "kb" / "claims.jsonl"
    claims = load_claims(claims_path) if claims_path.exists() else []
    graph_path = root / "kb" / "graph.json"
    edges = load_graph(graph_path).edges if graph_path.exists() else []
    registry_path = root / "sources" / "registry.yaml"
    sources = load_source_registry(registry_path).sources if registry_path.exists() else []

    out_dir.mkdir(parents=True, exist_ok=True)
    sqlite_path = out_dir / "pqc_kb.sqlite"
    if sqlite_path.exists():
        sqlite_path.unlink()

    vec_enabled = False
    embedding_dim = 0

    conn = sqlite3.connect(sqlite_path)
    try:
        _create_sqlite_schema(conn)
        _populate_sqlite(conn, entries, claims, edges)

        if enable_embeddings:
            active_embedder: EmbedderProtocol = embedder or FastEmbedder()
            embedding_dim = active_embedder.dim
            vec_enabled = _try_load_sqlite_vec(conn)

            claim_texts = [
                f"{c.subject_entity} {c.predicate} {c.claim_text}" for c in claims
            ]
            vectors = active_embedder.embed(claim_texts) if claim_texts else []

            if vec_enabled:
                conn.execute(
                    f"CREATE VIRTUAL TABLE vec_claims USING vec0("
                    f"claim_id TEXT PRIMARY KEY, embedding float[{embedding_dim}])"
                )
                for claim, vec in zip(claims, vectors, strict=True):
                    conn.execute(
                        "INSERT INTO vec_claims (claim_id, embedding) VALUES (?, ?)",
                        (claim.claim_id, _pack_f32(vec)),
                    )
            else:
                conn.execute(
                    "CREATE TABLE claim_embeddings ("
                    "claim_id TEXT PRIMARY KEY, embedding BLOB NOT NULL)"
                )
                for claim, vec in zip(claims, vectors, strict=True):
                    conn.execute(
                        "INSERT INTO claim_embeddings (claim_id, embedding) VALUES (?, ?)",
                        (claim.claim_id, _pack_f32(vec)),
                    )

        conn.commit()
    finally:
        conn.close()

    parquet_dir = out_dir / "parquet"
    _export_parquet(parquet_dir, entries, claims, edges, sources)

    return IndexBuildReport(
        sqlite_path=str(sqlite_path),
        parquet_dir=str(parquet_dir),
        entries_indexed=len(entries),
        claims_indexed=len(claims),
        edges_indexed=len(edges),
        vec_enabled=vec_enabled,
        embedding_dim=embedding_dim,
    )


def _fts_query(query: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9_]+", query)
    return " OR ".join(f'"{tok}"' for tok in tokens)


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = cast(
        sqlite3.Row | None,
        conn.execute(
            "SELECT 1 FROM sqlite_master WHERE name = ?",
            (table_name,),
        ).fetchone(),
    )
    return row is not None


def _row_to_claim_dict(row: sqlite3.Row) -> dict[str, object]:
    return {
        "claim_id": str(row["claim_id"]),
        "entry_id": str(row["entry_id"]),
        "subject_entity": str(row["subject_entity"]),
        "predicate": str(row["predicate"]),
        "claim_text": str(row["claim_text"]),
        "quote_span": str(row["quote_span"]),
        "quote_verified": bool(row["quote_verified"]),
        "source_url": str(row["source_url"]),
        "source_sha256": row["source_sha256"],
        "r2_key": row["r2_key"],
        "credibility_tier": str(row["credibility_tier"]),
        "status": str(row["status"]),
        "as_of": str(row["as_of"]),
    }


def search_sqlite_index(
    db_path: Path,
    query: str,
    *,
    limit: int = 5,
    query_embedding: list[float] | None = None,
    rrf_k: int = 60,
) -> list[dict[str, object]]:
    """Run hybrid FTS5 BM25 + vector RRF retrieval against `pqc_kb.sqlite`."""
    if limit <= 0:
        return []

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        candidate_limit = max(limit * 4, 20)
        claims_by_id: dict[str, dict[str, object]] = {}
        bm25_ranked: list[str] = []

        fts_expr = _fts_query(query)
        if fts_expr:
            fts_rows = conn.execute(
                """
                SELECT c.*, bm25(claims_fts) AS bm25_score
                FROM claims_fts
                JOIN claims c ON c.claim_id = claims_fts.claim_id
                WHERE claims_fts MATCH ?
                ORDER BY bm25(claims_fts) ASC
                LIMIT ?
                """,
                (fts_expr, candidate_limit),
            ).fetchall()
            for row in fts_rows:
                cid = str(row["claim_id"])
                claims_by_id[cid] = _row_to_claim_dict(row)
                bm25_ranked.append(cid)

        vec_ranked: list[str] = []
        if query_embedding is not None:
            if _table_exists(conn, "vec_claims") and _try_load_sqlite_vec(conn):
                vec_rows = conn.execute(
                    """
                    SELECT claim_id, distance
                    FROM vec_claims
                    WHERE embedding MATCH ? AND k = ?
                    ORDER BY distance ASC
                    """,
                    (_pack_f32(query_embedding), candidate_limit),
                ).fetchall()
                vec_ranked = [str(row["claim_id"]) for row in vec_rows]
            elif _table_exists(conn, "claim_embeddings"):
                emb_rows = conn.execute(
                    "SELECT claim_id, embedding FROM claim_embeddings"
                ).fetchall()
                scored: list[tuple[float, str]] = []
                for row in emb_rows:
                    cid = str(row["claim_id"])
                    blob = bytes(row["embedding"])
                    sim = _cosine_similarity(query_embedding, _unpack_f32(blob))
                    scored.append((sim, cid))
                scored.sort(key=lambda item: (-item[0], item[1]))
                vec_ranked = [cid for _, cid in scored[:candidate_limit]]

        missing_ids = [cid for cid in vec_ranked if cid not in claims_by_id]
        if missing_ids:
            placeholders = ", ".join("?" for _ in missing_ids)
            rows = conn.execute(
                f"SELECT * FROM claims WHERE claim_id IN ({placeholders})",
                missing_ids,
            ).fetchall()
            for row in rows:
                cid = str(row["claim_id"])
                claims_by_id[cid] = _row_to_claim_dict(row)

        rrf_scores: dict[str, float] = {}
        for rank, cid in enumerate(bm25_ranked, start=1):
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)
        for rank, cid in enumerate(vec_ranked, start=1):
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)

        ordered_ids = sorted(
            rrf_scores.keys(),
            key=lambda cid: (-rrf_scores[cid], cid),
        )[:limit]

        results: list[dict[str, object]] = []
        for cid in ordered_ids:
            item = dict(claims_by_id[cid])
            item["score"] = rrf_scores[cid]
            results.append(item)
        return results
    finally:
        conn.close()
