---
id: ietf-lamps-x509-pqc
title: "IETF LAMPS X.509 PQC Profiles: RFC 9881 (ML-DSA) and RFC 9935 (ML-KEM)"
domain: standards
status: active
credibility_tier: T1
credibility_score: 95
as_of: "2026-12-06"
published_at: "2025-11-01"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - ietf
  - lamps
  - x509
  - rfc-9881
  - rfc-9935
  - ml-dsa
  - ml-kem
sources:
  - url: "https://www.rfc-editor.org/rfc/rfc9881.txt"
    sha256: "20ae3b519bc69e32989fa6e625ab8746453eddf457e20ddbfd79d841a44237a2"
    snapshot_status: "archived"
    r2_key: "sha256/20/20ae3b519bc69e32989fa6e625ab8746453eddf457e20ddbfd79d841a44237a2.txt"
    fetched_at: "2026-12-06T08:29:25.348901+00:00"
    doc_type: "rfc_txt"
  - url: "https://www.rfc-editor.org/rfc/rfc9935.txt"
    sha256: "9a369bca93a613d0b89b8f4ed119ba9ded91c00acd97ae5b9a2f9b3f02e49b4f"
    snapshot_status: "archived"
    r2_key: "sha256/9a/9a369bca93a613d0b89b8f4ed119ba9ded91c00acd97ae5b9a2f9b3f02e49b4f.txt"
    fetched_at: "2026-12-06T08:29:25.678228+00:00"
    doc_type: "rfc_txt"
---

# IETF LAMPS X.509 PQC Profiles: RFC 9881 & RFC 9935

## Summary

The IETF LAMPS working group standardized X.509 Public Key Infrastructure (PKI) algorithm identifiers and certificate encodings for NIST PQC algorithms across **RFC 9881** (ML-DSA) and **RFC 9935** (ML-KEM).

## Certificate & Key Encodings

- **RFC 9881 (ML-DSA in X.509)**: Defines OIDs, `SubjectPublicKeyInfo`, and signature encodings for ML-DSA-44, ML-DSA-65, and ML-DSA-87 in X.509 certificates, CRLs, and CMS/PKCS#10.
- **RFC 9935 (ML-KEM in X.509)**: Defines OIDs and `SubjectPublicKeyInfo` encodings for ML-KEM-512, ML-KEM-768, and ML-KEM-1024 certificates used in key-encapsulation and CMS envelopes.

## Operational & Snapshot Notes

- **Snapshot Verification**: Primary RFC text snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
