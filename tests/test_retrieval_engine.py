"""Offline tests for the lightweight PQC KB retrieval engine."""

from __future__ import annotations

import gzip
import json
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import cast

import httpx
import respx

from pqc_kb.retrieval import (
    ClaimVerificationResponse,
    LineageResponse,
    RetrievalEngine,
    SearchResponse,
    SyncResult,
    sync_from_github_release,
)


def _write_fixture_kb(root: Path) -> None:
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "kb" / "entries" / "standards").mkdir(parents=True, exist_ok=True)
    (root / "kb" / "entries" / "compliance").mkdir(parents=True, exist_ok=True)

    (root / "config" / "retrieval.yaml").write_text(
        "\n".join(
            [
                'as_of: "2026-12-06"',
                'embedding_model: "BAAI/bge-small-en-v1.5"',
                "embedding_dim: 384",
                "rrf_k: 60",
                "tier_weights:",
                "  T1: 1.3",
                "  T2: 1.0",
                "  T3: 1.15",
                "  T4: 1.2",
                "abstain_threshold: 0.35",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    (root / "kb" / "entries" / "standards" / "fips-203.md").write_text(
        "\n".join(
            [
                "---",
                'id: "nist-fips-203"',
                'title: "NIST FIPS 203 ML-KEM Standard"',
                'domain: "standards"',
                'status: "active"',
                'credibility_tier: "T1"',
                "credibility_score: 95",
                'as_of: "2026-12-06"',
                'published_at: "2024-08-13"',
                'last_verified_at: "2026-12-06"',
                "supersedes: []",
                "superseded_by: null",
                'tags: ["ml-kem", "kyber", "kem"]',
                "sources:",
                '  - url: "https://csrc.nist.gov/pubs/fips/203/final"',
                "    sha256: null",
                '    snapshot_status: "pending"',
                "    r2_key: null",
                "    fetched_at: null",
                '    doc_type: "html"',
                "---",
                "NIST FIPS 203 standardizes ML-KEM for key encapsulation.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    (root / "kb" / "entries" / "standards" / "kyber-draft.md").write_text(
        "\n".join(
            [
                "---",
                'id: "kyber-round3-draft"',
                'title: "CRYSTALS-Kyber Round 3 Draft"',
                'domain: "standards"',
                'status: "superseded"',
                'credibility_tier: "T2"',
                "credibility_score: 65",
                'as_of: "2024-01-01"',
                'published_at: "2022-07-05"',
                'last_verified_at: "2024-08-13"',
                "supersedes: []",
                'superseded_by: "nist-fips-203"',
                'tags: ["kyber", "ml-kem"]',
                "sources:",
                '  - url: "https://pq-crystals.org/kyber/"',
                "    sha256: null",
                '    snapshot_status: "pending"',
                "    r2_key: null",
                "    fetched_at: null",
                '    doc_type: "html"',
                "---",
                "Draft specification for CRYSTALS-Kyber before ML-KEM standardization.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    (root / "kb" / "entries" / "compliance" / "eu-hybrid.md").write_text(
        "\n".join(
            [
                "---",
                'id: "eu-hybrid-guidance"',
                'title: "EU Hybrid PQC Guidance"',
                'domain: "compliance"',
                'status: "active"',
                'credibility_tier: "T1"',
                "credibility_score: 90",
                'as_of: "2026-12-06"',
                'published_at: "2025-05-01"',
                'last_verified_at: "2026-12-06"',
                "supersedes: []",
                "superseded_by: null",
                'tags: ["hybrid", "compliance"]',
                "sources:",
                '  - url: "https://example.eu/pqc-hybrid"',
                "    sha256: null",
                '    snapshot_status: "pending"',
                "    r2_key: null",
                "    fetched_at: null",
                '    doc_type: "html"',
                "---",
                "EU guidance recommends hybrid key exchange during transition.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    claims = [
        {
            "claim_id": "clm-1",
            "entry_id": "nist-fips-203",
            "subject_entity": "FIPS 203",
            "predicate": "standardizes",
            "claim_text": "FIPS 203 standardizes ML-KEM derived from CRYSTALS-Kyber.",
            "quote_span": "FIPS 203 standardizes ML-KEM.",
            "quote_verified": False,
            "source_url": "https://csrc.nist.gov/pubs/fips/203/final",
            "source_sha256": None,
            "r2_key": None,
            "credibility_tier": "T1",
            "status": "active",
            "as_of": "2026-12-06",
        },
        {
            "claim_id": "clm-2",
            "entry_id": "kyber-round3-draft",
            "subject_entity": "Kyber",
            "predicate": "status",
            "claim_text": "Kyber Round 3 draft was superseded by ML-KEM in FIPS 203.",
            "quote_span": "Kyber superseded by ML-KEM.",
            "quote_verified": False,
            "source_url": "https://pq-crystals.org/kyber/",
            "source_sha256": None,
            "r2_key": None,
            "credibility_tier": "T2",
            "status": "superseded",
            "as_of": "2024-08-13",
        },
        {
            "claim_id": "clm-div-us",
            "entry_id": "eu-hybrid-guidance",
            "subject_entity": "CNSA 2.0",
            "predicate": "hybrid_mode_policy",
            "claim_text": "US NSA CNSA 2.0 prefers pure PQC without hybrid modes.",
            "quote_span": "CNSA 2.0 pure PQC.",
            "quote_verified": False,
            "source_url": "https://example.gov/cnsa",
            "source_sha256": None,
            "r2_key": None,
            "credibility_tier": "T1",
            "status": "active",
            "as_of": "2026-12-06",
            "jurisdiction": "US_NSA",
            "stance": "pure_pqc",
        },
        {
            "claim_id": "clm-div-eu",
            "entry_id": "eu-hybrid-guidance",
            "subject_entity": "CNSA 2.0",
            "predicate": "hybrid_mode_policy",
            "claim_text": "EU BSI requires hybrid mode combining classical and PQC.",
            "quote_span": "BSI requires hybrid mode.",
            "quote_verified": False,
            "source_url": "https://example.eu/bsi",
            "source_sha256": None,
            "r2_key": None,
            "credibility_tier": "T1",
            "status": "active",
            "as_of": "2026-12-06",
            "jurisdiction": "EU_BSI",
            "stance": "hybrid_required",
        },
    ]
    (root / "kb" / "claims.jsonl").write_text(
        "\n".join(json.dumps(c) for c in claims) + "\n",
        encoding="utf-8",
    )

    graph = {
        "as_of": "2026-12-06",
        "edges": [
            {
                "source": "nist-fips-203",
                "target": "kyber-round3-draft",
                "relation": "supersedes",
                "entry_id": "nist-fips-203",
                "as_of": "2026-12-06",
            },
            {
                "source": "kyber-round3-draft",
                "target": "rsa-ecdh",
                "relation": "migrates_from",
                "entry_id": "kyber-round3-draft",
                "as_of": "2024-01-01",
            },
            {
                "source": "eu-hybrid-guidance",
                "target": "nist-fips-203",
                "relation": "references",
                "entry_id": "eu-hybrid-guidance",
                "as_of": "2026-12-06",
            },
        ],
    }
    (root / "kb" / "graph.json").write_text(json.dumps(graph, indent=2), encoding="utf-8")


def _build_fts_sqlite(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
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
                entry_id UNINDEXED, title, domain, tags, body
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
                claim_id UNINDEXED, entry_id UNINDEXED,
                subject_entity, predicate, claim_text, quote_span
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
        conn.execute(
            """
            INSERT INTO entries VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "nist-fips-203",
                "NIST FIPS 203 ML-KEM Standard",
                "standards",
                "active",
                "T1",
                95,
                "2026-12-06",
                "2024-08-13",
                "2026-12-06",
                "[]",
                None,
                json.dumps(["ml-kem", "kyber"]),
                json.dumps([{"url": "https://csrc.nist.gov/pubs/fips/203/final"}]),
                "NIST FIPS 203 standardizes ML-KEM for key encapsulation.",
            ),
        )
        conn.execute(
            "INSERT INTO entries_fts VALUES (?, ?, ?, ?, ?)",
            (
                "nist-fips-203",
                "NIST FIPS 203 ML-KEM Standard",
                "standards",
                "ml-kem kyber",
                "NIST FIPS 203 standardizes ML-KEM for key encapsulation.",
            ),
        )
        conn.execute(
            """
            INSERT INTO claims VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "clm-1",
                "nist-fips-203",
                "FIPS 203",
                "standardizes",
                "FIPS 203 standardizes ML-KEM derived from CRYSTALS-Kyber.",
                "FIPS 203 standardizes ML-KEM.",
                0,
                "https://csrc.nist.gov/pubs/fips/203/final",
                None,
                None,
                "T1",
                "active",
                "2026-12-06",
            ),
        )
        conn.execute(
            "INSERT INTO claims_fts VALUES (?, ?, ?, ?, ?, ?)",
            (
                "clm-1",
                "nist-fips-203",
                "FIPS 203",
                "standardizes",
                "FIPS 203 standardizes ML-KEM derived from CRYSTALS-Kyber.",
                "FIPS 203 standardizes ML-KEM.",
            ),
        )
        conn.commit()
    finally:
        conn.close()


def test_vercel_safe_no_heavy_imports() -> None:
    code = (
        "import sys; import pqc_kb.retrieval; "
        "heavy = [m for m in ('fastembed', 'pyarrow', 'sqlite_vec') if m in sys.modules]; "
        "assert not heavy, f'Unexpected heavy imports: {heavy}'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_lexical_search_filters_supersession_and_abstain(tmp_path: Path) -> None:
    _write_fixture_kb(tmp_path)
    engine = RetrievalEngine(tmp_path)

    resp = engine.search("ML-KEM")
    assert isinstance(resp, SearchResponse)
    assert resp.abstain is False
    assert len(resp.results) >= 1
    assert all(hit.status != "superseded" for hit in resp.results)
    assert resp.supersession_warnings == []

    # Including superseded entries surfaces warning
    resp_sup = engine.search("Kyber", include_superseded=True)
    assert resp_sup.abstain is False
    assert any(hit.status == "superseded" for hit in resp_sup.results)
    assert any("superseded by 'nist-fips-203'" in w for w in resp_sup.supersession_warnings)

    # Domain filter
    resp_comp = engine.search("hybrid", domain="compliance")
    assert resp_comp.abstain is False
    assert all(hit.domain == "compliance" for hit in resp_comp.results)

    # min_tier filter excludes T2 when min_tier="T1"
    resp_t1 = engine.search("Kyber", min_tier="T1", include_superseded=True)
    assert all(hit.credibility_tier == "T1" for hit in resp_t1.results)

    # Abstain on unmatched or empty query
    empty_resp = engine.search("   ")
    assert empty_resp.abstain is True
    assert empty_resp.results == []

    miss_resp = engine.search("quantum-teleportation-unrelated-xyz")
    assert miss_resp.abstain is True
    assert miss_resp.results == []


def test_sqlite_fts5_search(tmp_path: Path) -> None:
    _write_fixture_kb(tmp_path)
    db_path = tmp_path / ".cache" / "index" / "pqc_kb.sqlite"
    _build_fts_sqlite(db_path)

    engine = RetrievalEngine(tmp_path, db_path=db_path)
    resp = engine.search("ML-KEM", limit=5)
    assert resp.abstain is False
    assert len(resp.results) == 2
    assert {hit.kind for hit in resp.results} == {"entry", "claim"}


def test_get_entry(tmp_path: Path) -> None:
    _write_fixture_kb(tmp_path)
    engine = RetrievalEngine(tmp_path)

    data = engine.get_entry("nist-fips-203")
    assert data is not None
    assert isinstance(data["frontmatter"], dict)
    assert data["frontmatter"]["id"] == "nist-fips-203"
    assert "ML-KEM" in str(data["body"])
    assert isinstance(data["claims"], list)
    assert len(cast(list[object], data["claims"])) == 1
    assert isinstance(data["edges"], list)
    assert len(cast(list[object], data["edges"])) == 2

    assert engine.get_entry("does-not-exist") is None


def test_verify_claim_verdicts(tmp_path: Path) -> None:
    _write_fixture_kb(tmp_path)
    engine = RetrievalEngine(tmp_path)

    supported = engine.verify_claim("FIPS 203 standardizes ML-KEM")
    assert isinstance(supported, ClaimVerificationResponse)
    assert supported.verdict == "supported"
    assert len(supported.supporting_claims) >= 1

    contradicted = engine.verify_claim("FIPS 203 does not standardize ML-KEM")
    assert contradicted.verdict == "contradicted"
    assert len(contradicted.contradicting_claims) >= 1

    divergent = engine.verify_claim("CNSA 2.0 hybrid mode policy")
    assert divergent.verdict == "divergent"
    assert len(divergent.divergent_claims) == 2

    insufficient = engine.verify_claim("completely unrelated topic foo bar")
    assert insufficient.verdict == "insufficient_evidence"
    assert insufficient.supporting_claims == []


def test_trace_lineage_bfs(tmp_path: Path) -> None:
    _write_fixture_kb(tmp_path)
    engine = RetrievalEngine(tmp_path)

    depth1 = engine.trace_lineage("nist-fips-203", max_depth=1)
    assert isinstance(depth1, LineageResponse)
    assert depth1.nodes[0] == "nist-fips-203"
    assert set(depth1.nodes) == {"nist-fips-203", "kyber-round3-draft", "eu-hybrid-guidance"}
    assert len(depth1.edges) == 2

    depth2 = engine.trace_lineage("nist-fips-203", max_depth=2)
    assert "rsa-ecdh" in depth2.nodes
    assert len(depth2.edges) == 3

    unknown = engine.trace_lineage("unknown-entity", max_depth=2)
    assert unknown.nodes == ["unknown-entity"]
    assert unknown.edges == []


@respx.mock
def test_sync_from_github_release(tmp_path: Path) -> None:
    repo = "opnsrcntrbtr/post-quantum-cryptography-curated-kb"
    release_url = f"https://api.github.com/repos/{repo}/releases/latest"
    asset_url = "https://github.com/example/pqc_kb.sqlite.gz"
    raw_sqlite = b"SQLite format 3\x00test-payload"
    gz_payload = gzip.compress(raw_sqlite)

    respx.get(release_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "tag_name": "v0.1.0",
                "assets": [
                    {"name": "pqc_kb.sqlite.gz", "browser_download_url": asset_url},
                ],
            },
        )
    )
    respx.get(asset_url).mock(return_value=httpx.Response(200, content=gz_payload))

    dest_dir = tmp_path / "sync"
    result = sync_from_github_release(dest_dir, repo=repo)
    assert isinstance(result, SyncResult)
    assert result.downloaded is True
    assert result.tag == "v0.1.0"
    assert (dest_dir / "pqc_kb.sqlite").read_bytes() == raw_sqlite


@respx.mock
def test_sync_from_github_release_missing_or_404(tmp_path: Path) -> None:
    repo = "opnsrcntrbtr/post-quantum-cryptography-curated-kb"
    release_url = f"https://api.github.com/repos/{repo}/releases/latest"

    respx.get(release_url).mock(return_value=httpx.Response(404, json={"message": "Not Found"}))
    res_404 = sync_from_github_release(tmp_path / "s1", repo=repo)
    assert res_404.downloaded is False
    assert "404" in res_404.message

    respx.get(release_url).mock(
        return_value=httpx.Response(200, json={"tag_name": "v0.1.0", "assets": []})
    )
    res_no_asset = sync_from_github_release(tmp_path / "s2", repo=repo)
    assert res_no_asset.downloaded is False
    assert "pqc_kb.sqlite.gz" in res_no_asset.message


def test_hyphenated_pqc_tokenizer_ml_kem_does_not_match_ml_dsa(tmp_path: Path) -> None:
    _write_fixture_kb(tmp_path)
    (tmp_path / "kb" / "entries" / "standards" / "fips-204.md").write_text(
        "\n".join(
            [
                "---",
                'id: "nist-fips-204-ml-dsa"',
                'title: "NIST FIPS 204 ML-DSA Standard"',
                'domain: "standards"',
                'status: "active"',
                'credibility_tier: "T1"',
                "credibility_score: 95",
                'as_of: "2026-12-06"',
                'published_at: "2024-08-13"',
                'last_verified_at: "2026-12-06"',
                "supersedes: []",
                "superseded_by: null",
                'tags: ["ml-dsa", "dilithium", "signatures"]',
                "sources:",
                '  - url: "https://csrc.nist.gov/pubs/fips/204/final"',
                "    sha256: null",
                '    snapshot_status: "pending"',
                "    r2_key: null",
                "    fetched_at: null",
                '    doc_type: "html"',
                "---",
                "NIST FIPS 204 standardizes ML-DSA (ML-DSA-44, ML-DSA-65, ML-DSA-87).",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (tmp_path / "kb" / "entries" / "standards" / "ml-kem-params.md").write_text(
        "\n".join(
            [
                "---",
                'id: "ml-kem-parameter-sets"',
                'title: "ML-KEM-768 and ML-KEM-1024 Parameters"',
                'domain: "standards"',
                'status: "active"',
                'credibility_tier: "T1"',
                "credibility_score: 95",
                'as_of: "2026-12-06"',
                'published_at: "2024-08-13"',
                'last_verified_at: "2026-12-06"',
                "supersedes: []",
                "superseded_by: null",
                'tags: ["ml-kem-768", "ml-kem-1024"]',
                "sources:",
                '  - url: "https://csrc.nist.gov/pubs/fips/203/final"',
                "    sha256: null",
                '    snapshot_status: "pending"',
                "    r2_key: null",
                "    fetched_at: null",
                '    doc_type: "html"',
                "---",
                "ML-KEM-768 and ML-KEM-1024 are parameter sets for key encapsulation.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    engine = RetrievalEngine(tmp_path)
    resp = engine.search("ML-KEM", limit=10)
    assert resp.abstain is False
    returned_ids = {hit.entry_id for hit in resp.results}
    assert "nist-fips-203" in returned_ids
    assert "ml-kem-parameter-sets" in returned_ids
    assert "nist-fips-204-ml-dsa" not in returned_ids
