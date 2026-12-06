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
    (
        "NIST IR 8547 RSA ECDSA deprecated 2030-12-31 disallowed 2035-12-31",
        "nist-ir-8547-transition",
        "clm-ir8547-001",
    ),
    (
        "HQC Hamming Quasi-Cyclic Round 4 backup KEM 2025-03-11",
        "nist-hqc-round4-kem",
        "clm-hqc-001",
    ),
    (
        "X25519MLKEM768 TLS 1.3 NamedGroup 0x11EC RFC 10024",
        "ietf-rfc-10024-tls-mlkem",
        "clm-rfc10024-001",
    ),
    (
        "mlkem768x25519-sha256 SSH hybrid key exchange RFC 10042",
        "ietf-rfc-10042-ssh-mlkem",
        "clm-rfc10042-001",
    ),
    (
        "RFC 9881 RFC 9935 X.509 ML-DSA ML-KEM SubjectPublicKeyInfo",
        "ietf-lamps-x509-pqc",
        "clm-lamps-001",
    ),
    (
        "BSI TR-02102-1 ANSSI mandatory hybrid key establishment",
        "bsi-tr-02102-anssi-hybrid",
        "clm-bsianssi-001",
    ),
    (
        "OpenSSL 3.5 native ML-KEM ML-DSA SLH-DSA EVP_PKEY_encapsulate",
        "openssl-pqc-support",
        "clm-openssl-001",
    ),
    (
        "Open Quantum Safe liboqs oqs-provider OpenSSL 3 mlkem768 mldsa65",
        "oqs-liboqs-provider",
        "clm-oqs-002",
    ),
    (
        "BoringSSL AWS-LC FIPS 3.0 X25519MLKEM768 v1.68.0",
        "boringssl-aws-lc-pqc",
        "clm-boring-002",
    ),
    (
        "Go 1.24 crypto/mlkem X25519MLKEM768 CurvePreferences tlsmlkem",
        "go-stdlib-crypto-mlkem",
        "clm-gomlkem-002",
    ),
    (
        "NIST NCCoE SP 1800-38 CBOM cryptographic discovery phased migration",
        "nist-nccoe-pqc-migration-playbook",
        "clm-nccoe-001",
    ),
    (
        "KyberSlash1 KyberSlash2 division timing side-channel poly_tomsg poly_compress",
        "kyberslash-timing-side-channel",
        "clm-kyberslash-001",
    ),
    (
        "Castryck-Decru SIKE SIDH classical break Kani reducibility torsion points",
        "sike-sidh-classical-break",
        "clm-sike-001",
    ),
    (
        "NIST FIPS 206 FN-DSA FALCON draft compact NTRU lattice signature fixed-point",
        "nist-fips-206-fn-dsa-falcon",
        "clm-fips206-001",
    ),
    (
        "NIST SP 800-208 LMS HSS XMSS stateful hash-based firmware signing CNSA 2.0",
        "nist-sp-800-208-lms-xmss",
        "clm-sp800208-001",
    ),
    (
        "FrodoKEM Classic McEliece ISO 18033-2 BSI TR-02102-1 conservative KEM",
        "frodokem-classic-mceliece",
        "clm-frodomc-001",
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
