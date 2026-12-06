from __future__ import annotations

from pathlib import Path

from pqc_kb.index.build import HashEmbedder, build_index, search_sqlite_index

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

GOLDEN_QUERIES: list[tuple[str, str, str]] = [
    (
        "ML-KEM-768 encapsulation key 1184 bytes ciphertext 1088",
        "nist-fips-203-ml-kem",
        "clm-fips203-003",
    ),
    (
        "CRYSTALS-Dilithium FIPS 204 digital signature",
        "nist-fips-204-ml-dsa",
        "clm-fips204-001",
    ),
    (
        "SLH-DSA SPHINCS+ stateless hash-based SHAKE",
        "nist-fips-205-slh-dsa",
        "clm-fips205-001",
    ),
    (
        "NSA CNSA 2.0 2035 transition National Security Systems",
        "nsa-cnsa-2-0",
        "clm-cnsa20-003",
    ),
    (
        "RBI CERT-In cryptographic agility post-quantum readiness",
        "rbi-cert-in-pqc-readiness",
        "clm-rbicert-001",
    ),
    (
        "ML-DSA-65 1952 byte public key 3309 signature",
        "nist-fips-204-ml-dsa",
        "clm-fips204-003",
    ),
]


def test_grounded_retrieval_recall_at_5(tmp_path: Path) -> None:
    embedder = HashEmbedder(dim=384)
    report = build_index(REPO_ROOT, tmp_path / "index", embedder=embedder, enable_embeddings=True)
    db_path = Path(report.sqlite_path)

    hits = 0
    for query, expected_entry_id, expected_claim_id in GOLDEN_QUERIES:
        q_vec = embedder.embed([query])[0]
        results = search_sqlite_index(db_path, query, limit=5, query_embedding=q_vec)
        assert len(results) > 0, f"No results for query: {query}"

        for row in results:
            assert isinstance(row["quote_span"], str) and row["quote_span"].strip() != ""
            assert isinstance(row["source_url"], str) and row["source_url"].startswith("http")

        top_entries = {str(r["entry_id"]) for r in results}
        top_claims = {str(r["claim_id"]) for r in results}
        if expected_entry_id in top_entries and expected_claim_id in top_claims:
            hits += 1

    recall_at_5 = hits / len(GOLDEN_QUERIES)
    assert recall_at_5 == 1.0, f"Expected Recall@5 == 1.0, got {recall_at_5:.2f}"
