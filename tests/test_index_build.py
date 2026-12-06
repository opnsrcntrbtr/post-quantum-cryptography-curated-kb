from __future__ import annotations

import math
import sqlite3
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
import pytest

from pqc_kb.index.build import (
    HashEmbedder,
    build_index,
    search_sqlite_index,
)
from pqc_kb.index.hf_sync import sync_to_huggingface
from pqc_kb.loader import load_claims, load_entries

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_hash_embedder_deterministic_and_normalized() -> None:
    embedder = HashEmbedder(dim=384)
    v1 = embedder.embed(["NIST FIPS 203 ML-KEM"])[0]
    v2 = embedder.embed(["NIST FIPS 203 ML-KEM"])[0]
    v_empty = embedder.embed([""])[0]

    assert len(v1) == 384
    assert v1 == v2
    norm = math.sqrt(sum(x * x for x in v1))
    assert math.isclose(norm, 1.0, rel_tol=1e-6)
    assert all(x == 0.0 for x in v_empty)


def test_build_index_and_hybrid_search(tmp_path: Path) -> None:
    expected_entries = len(load_entries(REPO_ROOT / "kb" / "entries"))
    expected_claims = len(load_claims(REPO_ROOT / "kb" / "claims.jsonl"))
    out_dir = tmp_path / "index"
    embedder = HashEmbedder(dim=384)
    report = build_index(REPO_ROOT, out_dir, embedder=embedder, enable_embeddings=True)

    assert report.entries_indexed == expected_entries
    assert report.claims_indexed == expected_claims
    assert report.edges_indexed >= 4
    assert report.embedding_dim == 384

    db_path = Path(report.sqlite_path)
    parquet_dir = Path(report.parquet_dir)
    assert db_path.exists()
    pq_mod: Any = pq
    for name in ("entries.parquet", "claims.parquet", "graph_edges.parquet", "sources.parquet"):
        table: Any = pq_mod.read_table(parquet_dir / name)
        assert int(table.num_rows) >= 0

    assert int(pq_mod.read_table(parquet_dir / "entries.parquet").num_rows) == expected_entries
    assert int(pq_mod.read_table(parquet_dir / "claims.parquet").num_rows) == expected_claims

    query = "ML-KEM FIPS 203"
    q_vec = embedder.embed([query])[0]
    results = search_sqlite_index(db_path, query, limit=5, query_embedding=q_vec)
    assert len(results) > 0
    assert any(r["entry_id"] == "nist-fips-203-ml-kem" for r in results)


def test_build_index_no_embeddings_bm25_only(tmp_path: Path) -> None:
    out_dir = tmp_path / "index_no_vec"
    report = build_index(REPO_ROOT, out_dir, enable_embeddings=False)

    assert report.vec_enabled is False
    assert report.embedding_dim == 0
    results = search_sqlite_index(Path(report.sqlite_path), "SLH-DSA SPHINCS+", limit=5)
    assert len(results) > 0
    assert results[0]["entry_id"] == "nist-fips-205-slh-dsa"


def test_build_index_fallback_cosine_when_sqlite_vec_unavailable(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    def _disable_vec(_conn: sqlite3.Connection) -> bool:
        return False

    monkeypatch.setattr("pqc_kb.index.build._try_load_sqlite_vec", _disable_vec)

    out_dir = tmp_path / "index_fallback"
    embedder = HashEmbedder(dim=384)
    report = build_index(REPO_ROOT, out_dir, embedder=embedder, enable_embeddings=True)

    assert report.vec_enabled is False
    assert report.embedding_dim == 384

    expected_claims = len(load_claims(REPO_ROOT / "kb" / "claims.jsonl"))
    db_path = Path(report.sqlite_path)
    conn = sqlite3.connect(db_path)
    try:
        count = conn.execute("SELECT COUNT(*) FROM claim_embeddings").fetchone()[0]
        assert count == expected_claims
    finally:
        conn.close()

    q_vec = embedder.embed(["CNSA 2.0 2035"])[0]
    results = search_sqlite_index(db_path, "CNSA 2.0", limit=5, query_embedding=q_vec)
    assert len(results) > 0
    assert any(r["entry_id"] == "nsa-cnsa-2-0" for r in results)


def test_sync_to_huggingface_dry_run(tmp_path: Path) -> None:
    out_dir = tmp_path / "index"
    report = build_index(REPO_ROOT, out_dir, enable_embeddings=False)

    result = sync_to_huggingface(
        Path(report.parquet_dir),
        REPO_ROOT / "kb",
        repo_id="org/pqc-kb-test",
        dry_run=True,
    )
    assert result.dry_run is True
    assert result.repo_id == "org/pqc-kb-test"
    assert result.commit_url is None
    assert "data/entries.parquet" in result.files_uploaded
    assert "data/claims.parquet" in result.files_uploaded
    assert "kb/claims.jsonl" in result.files_uploaded
    assert "kb/graph.json" in result.files_uploaded


def test_sync_to_huggingface_requires_repo_id(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.delenv("HF_DATASET_REPO", raising=False)
    with pytest.raises(ValueError, match="repo_id"):
        sync_to_huggingface(tmp_path, REPO_ROOT / "kb", dry_run=True)
