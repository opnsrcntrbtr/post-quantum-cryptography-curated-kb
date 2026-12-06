"""Lightweight, Vercel-safe retrieval engine for the PQC Knowledge Base."""

from __future__ import annotations

import gzip
import json
import re
import sqlite3
from collections import deque
from pathlib import Path
from typing import Literal, cast

import httpx
from pydantic import BaseModel, Field

from pqc_kb.loader import (
    ParsedEntry,
    load_claims,
    load_entries,
    load_graph,
    load_retrieval_config,
)
from pqc_kb.schemas import (
    AtomicClaim,
    CredibilityTier,
    EntryDomain,
    EntryStatus,
    GraphEdge,
    RetrievalConfig,
)
from pqc_kb.verify.grounding import classify_claim_conflicts

_TIER_RANK: dict[CredibilityTier, int] = {
    "T1": 4,
    "T4": 3,
    "T3": 2,
    "T2": 1,
}

_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "have",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "was",
        "were",
        "with",
    }
)

_NEGATION_WORDS: frozenset[str] = frozenset(
    {
        "not",
        "never",
        "no",
        "none",
        "neither",
        "cannot",
        "cant",
        "doesnt",
        "dont",
        "isnt",
        "arent",
        "prohibited",
        "forbidden",
        "invalid",
        "false",
    }
)

_DEFAULT_RETRIEVAL_CONFIG = RetrievalConfig(
    as_of="2026-12-06",
    embedding_model="BAAI/bge-small-en-v1.5",
    embedding_dim=384,
    rrf_k=60,
    tier_weights={"T1": 1.3, "T2": 1.0, "T3": 1.15, "T4": 1.2},
    abstain_threshold=0.35,
)


class SearchHit(BaseModel):
    """Single ranked entry or claim returned by `RetrievalEngine.search`."""

    kind: Literal["entry", "claim"]
    entry_id: str
    title: str
    domain: EntryDomain
    credibility_tier: CredibilityTier
    credibility_score: int
    status: EntryStatus
    score: float
    snippet: str
    quote_span: str | None = None
    quote_verified: bool = False
    source_url: str | None = None
    as_of: str
    superseded_by: str | None = None
    jurisdiction: str | None = None
    stance: str | None = None


class SearchResponse(BaseModel):
    """Response envelope for `RetrievalEngine.search` with abstention support."""

    query: str
    abstain: bool
    abstain_reason: str | None = None
    results: list[SearchHit]
    supersession_warnings: list[str] = Field(default_factory=list)


class ClaimVerificationResponse(BaseModel):
    """Verdict and evidence claims for `RetrievalEngine.verify_claim`."""

    claim_text: str
    verdict: Literal["supported", "contradicted", "divergent", "insufficient_evidence"]
    supporting_claims: list[AtomicClaim]
    contradicting_claims: list[AtomicClaim]
    divergent_claims: list[AtomicClaim]
    summary: str


class LineageResponse(BaseModel):
    """BFS neighborhood subgraph returned by `RetrievalEngine.trace_lineage`."""

    entity: str
    depth: int
    nodes: list[str]
    edges: list[GraphEdge]


class SyncResult(BaseModel):
    """Outcome of syncing `pqc_kb.sqlite.gz` from a GitHub Release."""

    repo: str
    tag: str
    downloaded: bool
    dest_path: str
    message: str


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower())


def _content_tokens(text: str) -> set[str]:
    return {tok for tok in _tokenize(text) if tok not in _STOPWORDS}


def _fts_query(query: str) -> str:
    tokens = _tokenize(query)
    return " OR ".join(f'"{tok}"' for tok in tokens)


def _snippet(text: str, max_len: int = 240) -> str:
    collapsed = " ".join(text.split())
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[: max_len - 3].rstrip() + "..."


def _token_matches(query_tok: str, doc_tokens: set[str]) -> bool:
    if query_tok in doc_tokens:
        return True
    prefix = f"{query_tok}-"
    return any(doc_tok.startswith(prefix) for doc_tok in doc_tokens)


def _score_tokens(
    query_tokens: set[str],
    doc_tokens: set[str],
    *,
    rank: int = 1,
    tier_weight: float = 1.0,
    query_text: str | None = None,
    doc_text: str | None = None,
) -> float:
    if not query_tokens or not doc_tokens:
        return 0.0
    matched = sum(1 for tok in query_tokens if _token_matches(tok, doc_tokens))
    if matched == 0:
        return 0.0
    coverage = matched / len(query_tokens)
    rank_factor = 1.0 / (1.0 + (rank - 1) * 0.1)
    boost = 0.0
    if query_text and doc_text:
        q_norm = " ".join(query_text.lower().split())
        d_norm = " ".join(doc_text.lower().split())
        if q_norm and q_norm in d_norm:
            boost = 0.15
    return round((0.7 * coverage + 0.3 * rank_factor + boost) * tier_weight, 4)


def _tier_allowed(tier: CredibilityTier, min_tier: CredibilityTier | None) -> bool:
    if min_tier is None:
        return True
    return _TIER_RANK[tier] >= _TIER_RANK[min_tier]


def _default_score_for_tier(tier: CredibilityTier) -> int:
    return {"T1": 90, "T4": 80, "T3": 75, "T2": 60}[tier]


class RetrievalEngine:
    """Lightweight retrieval, verification, and lineage engine over the PQC KB."""

    def __init__(self, root: Path, *, db_path: Path | None = None) -> None:
        self.root = root
        self.db_path = (
            db_path if db_path is not None else root / ".cache" / "index" / "pqc_kb.sqlite"
        )
        config_path = root / "config" / "retrieval.yaml"
        if config_path.exists():
            self.config: RetrievalConfig = load_retrieval_config(config_path)
        else:
            self.config = _DEFAULT_RETRIEVAL_CONFIG

    def _load_entries_map(self) -> dict[str, ParsedEntry]:
        entries = load_entries(self.root / "kb" / "entries")
        return {entry.frontmatter.id: entry for entry in entries}

    def _load_claims_list(self) -> list[AtomicClaim]:
        claims_path = self.root / "kb" / "claims.jsonl"
        if claims_path.exists():
            return load_claims(claims_path)
        if self.db_path.exists():
            return self._load_claims_from_sqlite()
        return []

    def _load_claims_from_sqlite(self) -> list[AtomicClaim]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute("SELECT * FROM claims").fetchall()
            claims: list[AtomicClaim] = []
            for row in rows:
                keys = set(row.keys())
                claims.append(
                    AtomicClaim(
                        claim_id=str(row["claim_id"]),
                        entry_id=str(row["entry_id"]),
                        subject_entity=str(row["subject_entity"]),
                        predicate=str(row["predicate"]),
                        claim_text=str(row["claim_text"]),
                        quote_span=str(row["quote_span"]),
                        quote_verified=bool(row["quote_verified"]),
                        source_url=str(row["source_url"]),
                        source_sha256=(
                            str(row["source_sha256"]) if row["source_sha256"] is not None else None
                        ),
                        r2_key=str(row["r2_key"]) if row["r2_key"] is not None else None,
                        credibility_tier=cast(CredibilityTier, str(row["credibility_tier"])),
                        status=cast(EntryStatus, str(row["status"])),
                        as_of=str(row["as_of"]),
                        jurisdiction=(
                            row["jurisdiction"]
                            if "jurisdiction" in keys and row["jurisdiction"] is not None
                            else None
                        ),
                        stance=(
                            row["stance"]
                            if "stance" in keys and row["stance"] is not None
                            else None
                        ),
                    )
                )
            return claims
        finally:
            conn.close()

    def _load_edges_list(self) -> list[GraphEdge]:
        graph_path = self.root / "kb" / "graph.json"
        if graph_path.exists():
            return load_graph(graph_path).edges
        if self.db_path.exists():
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            try:
                rows = conn.execute(
                    "SELECT source, target, relation, entry_id, as_of FROM graph_edges"
                ).fetchall()
                return [
                    GraphEdge.model_validate(
                        {
                            "source": str(row["source"]),
                            "target": str(row["target"]),
                            "relation": str(row["relation"]),
                            "entry_id": str(row["entry_id"]),
                            "as_of": str(row["as_of"]),
                        }
                    )
                    for row in rows
                ]
            finally:
                conn.close()
        return []

    def search(
        self,
        query: str,
        *,
        domain: EntryDomain | None = None,
        min_tier: CredibilityTier | None = None,
        include_superseded: bool = False,
        limit: int = 10,
    ) -> SearchResponse:
        """Search entries and claims using SQLite FTS5 when present, else lexical scoring."""
        if not query.strip() or limit <= 0:
            reason = "Empty query." if not query.strip() else "Limit must be positive."
            return SearchResponse(query=query, abstain=True, abstain_reason=reason, results=[])

        query_tokens = _content_tokens(query) or set(_tokenize(query))
        if not query_tokens:
            return SearchResponse(
                query=query,
                abstain=True,
                abstain_reason="Query contains no searchable tokens.",
                results=[],
            )

        if self.db_path.exists():
            hits = self._search_sqlite(
                query,
                query_tokens,
                domain=domain,
                min_tier=min_tier,
                include_superseded=include_superseded,
                limit=limit,
            )
        else:
            hits = self._search_lexical(
                query,
                query_tokens,
                domain=domain,
                min_tier=min_tier,
                include_superseded=include_superseded,
                limit=limit,
            )

        if not hits:
            return SearchResponse(
                query=query,
                abstain=True,
                abstain_reason="No matching entries or claims found.",
                results=[],
            )

        top_score = max(hit.score for hit in hits)
        if top_score < self.config.abstain_threshold:
            return SearchResponse(
                query=query,
                abstain=True,
                abstain_reason=(
                    f"Top score {top_score:.3f} is below abstain_threshold "
                    f"{self.config.abstain_threshold:.3f}."
                ),
                results=[],
            )

        warnings: list[str] = []
        seen_warnings: set[str] = set()
        for hit in hits:
            if hit.status == "superseded" or hit.superseded_by is not None:
                target = hit.superseded_by or "a newer entry"
                msg = f"Entry '{hit.entry_id}' is superseded by '{target}'."
                if msg not in seen_warnings:
                    seen_warnings.add(msg)
                    warnings.append(msg)

        return SearchResponse(
            query=query,
            abstain=False,
            results=hits,
            supersession_warnings=warnings,
        )

    def _search_sqlite(
        self,
        query: str,
        query_tokens: set[str],
        *,
        domain: EntryDomain | None,
        min_tier: CredibilityTier | None,
        include_superseded: bool,
        limit: int,
    ) -> list[SearchHit]:
        fts_expr = _fts_query(query)
        if not fts_expr:
            return []

        candidate_limit = max(limit * 4, 25)
        hits: list[SearchHit] = []
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            entry_rows = conn.execute(
                """
                SELECT e.*, bm25(entries_fts) AS bm25_score
                FROM entries_fts
                JOIN entries e ON e.id = entries_fts.entry_id
                WHERE entries_fts MATCH ?
                ORDER BY bm25(entries_fts) ASC
                LIMIT ?
                """,
                (fts_expr, candidate_limit),
            ).fetchall()

            entries_meta: dict[str, sqlite3.Row] = {}
            for rank, row in enumerate(entry_rows, start=1):
                entry_id = str(row["id"])
                entries_meta[entry_id] = row
                row_domain = cast(EntryDomain, str(row["domain"]))
                row_tier = cast(CredibilityTier, str(row["credibility_tier"]))
                row_status = cast(EntryStatus, str(row["status"]))
                if domain is not None and row_domain != domain:
                    continue
                if not _tier_allowed(row_tier, min_tier):
                    continue
                if not include_superseded and row_status == "superseded":
                    continue

                tags_raw: object = json.loads(str(row["tags_json"]))
                tags_list = cast(list[object], tags_raw) if isinstance(tags_raw, list) else []
                tags_text = " ".join(str(t) for t in tags_list)
                sources_raw: object = json.loads(str(row["sources_json"]))
                source_url: str | None = None
                if isinstance(sources_raw, list) and sources_raw:
                    sources_list = cast(list[object], sources_raw)
                    first_src = sources_list[0]
                    if isinstance(first_src, dict):
                        first_src_dict = cast(dict[str, object], first_src)
                        if "url" in first_src_dict:
                            source_url = str(first_src_dict["url"])

                entry_text = f"{row['title']} {row['domain']} {tags_text} {row['body']}"
                doc_tokens = _content_tokens(entry_text)
                tier_weight = self.config.tier_weights.get(row_tier, 1.0)
                score = _score_tokens(
                    query_tokens,
                    doc_tokens,
                    rank=rank,
                    tier_weight=tier_weight,
                    query_text=query,
                    doc_text=entry_text,
                )
                if score <= 0.0:
                    continue

                hits.append(
                    SearchHit(
                        kind="entry",
                        entry_id=entry_id,
                        title=str(row["title"]),
                        domain=row_domain,
                        credibility_tier=row_tier,
                        credibility_score=int(row["credibility_score"]),
                        status=row_status,
                        score=score,
                        snippet=_snippet(str(row["body"])),
                        source_url=source_url,
                        as_of=str(row["as_of"]),
                        superseded_by=(
                            str(row["superseded_by"])
                            if row["superseded_by"] is not None
                            else None
                        ),
                    )
                )

            claim_rows = conn.execute(
                """
                SELECT c.*,
                       e.title AS entry_title,
                       e.domain AS entry_domain,
                       e.credibility_score AS entry_credibility_score,
                       e.superseded_by AS entry_superseded_by,
                       bm25(claims_fts) AS bm25_score
                FROM claims_fts
                JOIN claims c ON c.claim_id = claims_fts.claim_id
                LEFT JOIN entries e ON e.id = c.entry_id
                WHERE claims_fts MATCH ?
                ORDER BY bm25(claims_fts) ASC
                LIMIT ?
                """,
                (fts_expr, candidate_limit),
            ).fetchall()

            for rank, row in enumerate(claim_rows, start=1):
                row_tier = cast(CredibilityTier, str(row["credibility_tier"]))
                row_status = cast(EntryStatus, str(row["status"]))
                row_domain = cast(
                    EntryDomain,
                    str(row["entry_domain"]) if row["entry_domain"] is not None else "standards",
                )
                if domain is not None and row_domain != domain:
                    continue
                if not _tier_allowed(row_tier, min_tier):
                    continue
                if not include_superseded and row_status == "superseded":
                    continue

                claim_text_all = (
                    f"{row['subject_entity']} {row['predicate']} "
                    f"{row['claim_text']} {row['quote_span']}"
                )
                doc_tokens = _content_tokens(claim_text_all)
                tier_weight = self.config.tier_weights.get(row_tier, 1.0)
                score = _score_tokens(
                    query_tokens,
                    doc_tokens,
                    rank=rank,
                    tier_weight=tier_weight,
                    query_text=query,
                    doc_text=claim_text_all,
                )
                if score <= 0.0:
                    continue

                keys = set(row.keys())
                cred_score = (
                    int(row["entry_credibility_score"])
                    if row["entry_credibility_score"] is not None
                    else _default_score_for_tier(row_tier)
                )
                hits.append(
                    SearchHit(
                        kind="claim",
                        entry_id=str(row["entry_id"]),
                        title=(
                            str(row["entry_title"])
                            if row["entry_title"] is not None
                            else str(row["subject_entity"])
                        ),
                        domain=row_domain,
                        credibility_tier=row_tier,
                        credibility_score=cred_score,
                        status=row_status,
                        score=score,
                        snippet=_snippet(str(row["claim_text"])),
                        quote_span=str(row["quote_span"]),
                        quote_verified=bool(row["quote_verified"]),
                        source_url=str(row["source_url"]),
                        as_of=str(row["as_of"]),
                        superseded_by=(
                            str(row["entry_superseded_by"])
                            if row["entry_superseded_by"] is not None
                            else None
                        ),
                        jurisdiction=(
                            str(row["jurisdiction"])
                            if "jurisdiction" in keys and row["jurisdiction"] is not None
                            else None
                        ),
                        stance=(
                            str(row["stance"])
                            if "stance" in keys and row["stance"] is not None
                            else None
                        ),
                    )
                )
        finally:
            conn.close()

        hits.sort(key=lambda h: (-h.score, h.kind, h.entry_id, h.title))
        return hits[:limit]

    def _search_lexical(
        self,
        query: str,
        query_tokens: set[str],
        *,
        domain: EntryDomain | None,
        min_tier: CredibilityTier | None,
        include_superseded: bool,
        limit: int,
    ) -> list[SearchHit]:
        entries_map = self._load_entries_map()
        claims = self._load_claims_list()
        hits: list[SearchHit] = []

        for entry in entries_map.values():
            fm = entry.frontmatter
            if domain is not None and fm.domain != domain:
                continue
            if not _tier_allowed(fm.credibility_tier, min_tier):
                continue
            if not include_superseded and fm.status == "superseded":
                continue

            entry_text = f"{fm.id} {fm.title} {fm.domain} {' '.join(fm.tags)} {entry.body}"
            doc_tokens = _content_tokens(entry_text)
            tier_weight = self.config.tier_weights.get(fm.credibility_tier, 1.0)
            score = _score_tokens(
                query_tokens,
                doc_tokens,
                rank=1,
                tier_weight=tier_weight,
                query_text=query,
                doc_text=entry_text,
            )
            if score <= 0.0:
                continue

            hits.append(
                SearchHit(
                    kind="entry",
                    entry_id=fm.id,
                    title=fm.title,
                    domain=fm.domain,
                    credibility_tier=fm.credibility_tier,
                    credibility_score=fm.credibility_score,
                    status=fm.status,
                    score=score,
                    snippet=_snippet(entry.body),
                    source_url=fm.sources[0].url if fm.sources else None,
                    as_of=fm.as_of,
                    superseded_by=fm.superseded_by,
                )
            )

        for claim in claims:
            parent = entries_map.get(claim.entry_id)
            claim_domain: EntryDomain = parent.frontmatter.domain if parent else "standards"
            if domain is not None and claim_domain != domain:
                continue
            if not _tier_allowed(claim.credibility_tier, min_tier):
                continue
            if not include_superseded and claim.status == "superseded":
                continue

            claim_text_all = (
                f"{claim.subject_entity} {claim.predicate} "
                f"{claim.claim_text} {claim.quote_span}"
            )
            doc_tokens = _content_tokens(claim_text_all)
            tier_weight = self.config.tier_weights.get(claim.credibility_tier, 1.0)
            score = _score_tokens(
                query_tokens,
                doc_tokens,
                rank=1,
                tier_weight=tier_weight,
                query_text=query,
                doc_text=claim_text_all,
            )
            if score <= 0.0:
                continue

            hits.append(
                SearchHit(
                    kind="claim",
                    entry_id=claim.entry_id,
                    title=parent.frontmatter.title if parent else claim.subject_entity,
                    domain=claim_domain,
                    credibility_tier=claim.credibility_tier,
                    credibility_score=(
                        parent.frontmatter.credibility_score
                        if parent
                        else _default_score_for_tier(claim.credibility_tier)
                    ),
                    status=claim.status,
                    score=score,
                    snippet=_snippet(claim.claim_text),
                    quote_span=claim.quote_span,
                    quote_verified=claim.quote_verified,
                    source_url=claim.source_url,
                    as_of=claim.as_of,
                    superseded_by=parent.frontmatter.superseded_by if parent else None,
                    jurisdiction=claim.jurisdiction,
                    stance=claim.stance,
                )
            )

        hits.sort(key=lambda h: (-h.score, h.kind, h.entry_id, h.title))
        return hits[:limit]

    def get_entry(self, entry_id: str) -> dict[str, object] | None:
        """Return frontmatter, body, claims, and graph edges for `entry_id`."""
        entries_map = self._load_entries_map()
        entry = entries_map.get(entry_id)

        frontmatter_dict: dict[str, object] | None = None
        body_text = ""

        if entry is not None:
            frontmatter_dict = entry.frontmatter.model_dump()
            body_text = entry.body
        elif self.db_path.exists():
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            try:
                row = conn.execute(
                    "SELECT * FROM entries WHERE id = ?",
                    (entry_id,),
                ).fetchone()
                if row is not None:
                    frontmatter_dict = {
                        "id": str(row["id"]),
                        "title": str(row["title"]),
                        "domain": str(row["domain"]),
                        "status": str(row["status"]),
                        "credibility_tier": str(row["credibility_tier"]),
                        "credibility_score": int(row["credibility_score"]),
                        "as_of": str(row["as_of"]),
                        "published_at": str(row["published_at"]),
                        "last_verified_at": str(row["last_verified_at"]),
                        "supersedes": json.loads(str(row["supersedes_json"])),
                        "superseded_by": row["superseded_by"],
                        "tags": json.loads(str(row["tags_json"])),
                        "sources": json.loads(str(row["sources_json"])),
                    }
                    body_text = str(row["body"])
            finally:
                conn.close()

        if frontmatter_dict is None:
            return None

        claims = [c.model_dump() for c in self._load_claims_list() if c.entry_id == entry_id]
        edges = [
            e.model_dump()
            for e in self._load_edges_list()
            if e.entry_id == entry_id or e.source == entry_id or e.target == entry_id
        ]
        return {
            "frontmatter": frontmatter_dict,
            "body": body_text,
            "claims": claims,
            "edges": edges,
        }

    def verify_claim(self, claim_text: str) -> ClaimVerificationResponse:
        """Match active KB claims by token/entity overlap and classify support or conflict."""
        query_tokens = _content_tokens(claim_text)
        if not query_tokens:
            return ClaimVerificationResponse(
                claim_text=claim_text,
                verdict="insufficient_evidence",
                supporting_claims=[],
                contradicting_claims=[],
                divergent_claims=[],
                summary="Claim text contains no verifiable tokens.",
            )

        active_claims = [c for c in self._load_claims_list() if c.status == "active"]
        scored_matches: list[tuple[float, AtomicClaim]] = []
        lower_query = claim_text.lower()

        for claim in active_claims:
            claim_tokens = _content_tokens(
                f"{claim.subject_entity} {claim.predicate} {claim.claim_text}"
            )
            overlap = query_tokens & claim_tokens
            if not overlap:
                continue
            coverage = len(overlap) / len(query_tokens)
            entity_match = claim.subject_entity.lower() in lower_query
            if coverage >= 0.35 or len(overlap) >= 2 or (entity_match and len(overlap) >= 1):
                score = coverage + (0.25 if entity_match else 0.0)
                scored_matches.append((score, claim))

        if not scored_matches:
            return ClaimVerificationResponse(
                claim_text=claim_text,
                verdict="insufficient_evidence",
                supporting_claims=[],
                contradicting_claims=[],
                divergent_claims=[],
                summary="No active claims in the knowledge base matched the input claim.",
            )

        scored_matches.sort(key=lambda item: (-item[0], item[1].claim_id))
        matched_claims = [claim for _, claim in scored_matches]

        contradictions, divergences = classify_claim_conflicts(matched_claims)
        contradiction_ids = {cid for w in contradictions for cid in w.claim_ids}
        divergence_ids = {cid for d in divergences for cid in d.claim_ids}

        query_negated = bool(set(_tokenize(claim_text)) & _NEGATION_WORDS)
        negation_contradictions: list[AtomicClaim] = []
        supporting: list[AtomicClaim] = []
        contradicting: list[AtomicClaim] = []
        divergent: list[AtomicClaim] = []

        for claim in matched_claims:
            if claim.claim_id in contradiction_ids:
                contradicting.append(claim)
                continue
            if claim.claim_id in divergence_ids:
                divergent.append(claim)
                continue
            claim_negated = bool(set(_tokenize(claim.claim_text)) & _NEGATION_WORDS)
            if query_negated != claim_negated:
                negation_contradictions.append(claim)
            else:
                supporting.append(claim)

        contradicting.extend(negation_contradictions)

        if contradicting:
            verdict: Literal["supported", "contradicted", "divergent", "insufficient_evidence"] = (
                "contradicted"
            )
            summary = (
                f"Contradicted against {len(contradicting)} active claim(s): "
                + ", ".join(c.claim_id for c in contradicting)
                + "."
            )
        elif divergent:
            verdict = "divergent"
            summary = (
                f"Jurisdictional stance divergence across {len(divergent)} active claim(s): "
                + ", ".join(c.claim_id for c in divergent)
                + "."
            )
        else:
            verdict = "supported"
            summary = (
                f"Supported by {len(supporting)} active claim(s): "
                + ", ".join(c.claim_id for c in supporting)
                + "."
            )

        return ClaimVerificationResponse(
            claim_text=claim_text,
            verdict=verdict,
            supporting_claims=supporting,
            contradicting_claims=contradicting,
            divergent_claims=divergent,
            summary=summary,
        )

    def trace_lineage(self, entity_id: str, *, max_depth: int = 3) -> LineageResponse:
        """Perform BFS traversal over `kb/graph.json` up to `max_depth` hops."""
        if max_depth < 0:
            max_depth = 0

        all_edges = self._load_edges_list()
        visited_nodes: list[str] = [entity_id]
        seen_nodes: set[str] = {entity_id}
        collected_edges: list[GraphEdge] = []
        seen_edge_keys: set[tuple[str, str, str, str]] = set()

        queue: deque[tuple[str, int]] = deque([(entity_id, 0)])
        while queue:
            current, depth = queue.popleft()
            if depth >= max_depth:
                continue
            for edge in all_edges:
                if edge.source != current and edge.target != current:
                    continue
                edge_key = (edge.source, edge.target, edge.relation, edge.entry_id)
                if edge_key not in seen_edge_keys:
                    seen_edge_keys.add(edge_key)
                    collected_edges.append(edge)
                neighbor = edge.target if edge.source == current else edge.source
                if neighbor not in seen_nodes:
                    seen_nodes.add(neighbor)
                    visited_nodes.append(neighbor)
                    queue.append((neighbor, depth + 1))

        return LineageResponse(
            entity=entity_id,
            depth=max_depth,
            nodes=visited_nodes,
            edges=collected_edges,
        )


def sync_from_github_release(
    dest_dir: Path,
    *,
    repo: str = "opnsrcntrbtr/post-quantum-cryptography-curated-kb",
    client: httpx.Client | None = None,
) -> SyncResult:
    """Download and decompress `pqc_kb.sqlite.gz` from the latest GitHub Release."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / "pqc_kb.sqlite"
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"

    own_client = client is None
    active_client = (
        client if client is not None else httpx.Client(follow_redirects=True, timeout=30.0)
    )
    try:
        try:
            resp = active_client.get(
                api_url,
                headers={"Accept": "application/vnd.github+json"},
            )
        except httpx.HTTPError as exc:
            return SyncResult(
                repo=repo,
                tag="",
                downloaded=False,
                dest_path=str(dest_path),
                message=f"Failed to query GitHub Releases API: {exc}",
            )

        if resp.status_code != 200:
            return SyncResult(
                repo=repo,
                tag="",
                downloaded=False,
                dest_path=str(dest_path),
                message=f"No release available (HTTP {resp.status_code}).",
            )

        payload: object = resp.json()
        if not isinstance(payload, dict):
            return SyncResult(
                repo=repo,
                tag="",
                downloaded=False,
                dest_path=str(dest_path),
                message="Unexpected GitHub Releases API response payload.",
            )

        payload_dict = cast(dict[str, object], payload)
        tag = str(payload_dict.get("tag_name") or "")
        assets_raw = payload_dict.get("assets")
        assets = cast(list[object], assets_raw) if isinstance(assets_raw, list) else []

        asset_url: str | None = None
        for asset in assets:
            if isinstance(asset, dict):
                asset_dict = cast(dict[str, object], asset)
                if asset_dict.get("name") == "pqc_kb.sqlite.gz":
                    raw_url = asset_dict.get("browser_download_url") or asset_dict.get("url")
                    if raw_url is not None:
                        asset_url = str(raw_url)
                        break

        if asset_url is None:
            return SyncResult(
                repo=repo,
                tag=tag,
                downloaded=False,
                dest_path=str(dest_path),
                message=f"Release {tag or 'latest'} does not contain 'pqc_kb.sqlite.gz'.",
            )

        try:
            asset_resp = active_client.get(asset_url)
            _ = asset_resp.raise_for_status()
            decompressed = gzip.decompress(asset_resp.content)
        except (httpx.HTTPError, OSError, EOFError) as exc:
            return SyncResult(
                repo=repo,
                tag=tag,
                downloaded=False,
                dest_path=str(dest_path),
                message=f"Failed to download or decompress asset: {exc}",
            )

        _ = dest_path.write_bytes(decompressed)
        return SyncResult(
            repo=repo,
            tag=tag,
            downloaded=True,
            dest_path=str(dest_path),
            message=f"Downloaded and decompressed pqc_kb.sqlite from {repo}@{tag}.",
        )
    finally:
        if own_client:
            active_client.close()
