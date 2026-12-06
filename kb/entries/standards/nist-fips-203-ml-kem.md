---
id: nist-fips-203-ml-kem
title: "NIST FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism (ML-KEM)"
domain: standards
status: active
credibility_tier: T1
credibility_score: 95
as_of: "2026-12-06"
published_at: "2024-08-13"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - nist
  - fips-203
  - ml-kem
  - kyber
  - kem
  - lattice
sources:
  - url: "https://csrc.nist.gov/pubs/fips/203/final"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.203.pdf"
    sha256: "fe1f12f32a7e44ec9fdebbf400cda843a40b506dee676725234dc6f7923b6cac"
    snapshot_status: "archived"
    r2_key: "sha256/fe/fe1f12f32a7e44ec9fdebbf400cda843a40b506dee676725234dc6f7923b6cac.pdf"
    fetched_at: "2026-12-06T08:46:44.436720+00:00"
    doc_type: "pdf"
---

# NIST FIPS 203: ML-KEM

## Summary

NIST FIPS 203 specifies the Module-Lattice-Based Key-Encapsulation Mechanism (**ML-KEM**), derived from the CRYSTALS-Kyber submission to the NIST Post-Quantum Cryptography Standardization process. It is the primary general-purpose post-quantum KEM standardized for replacing RSA and ECDH key establishment.

## Parameter Sets

- **ML-KEM-512**: NIST security category 1 (comparable to AES-128).
- **ML-KEM-768**: NIST security category 3 (comparable to AES-192); recommended default for general TLS and hybrid key exchange (e.g., `X25519MLKEM768`).
- **ML-KEM-1024**: NIST security category 5 (comparable to AES-256); mandated for CNSA 2.0 high-assurance environments.

## Operational & Migration Notes

- **Key & Ciphertext Sizes**: Larger than X25519/P-256 (ML-KEM-768 encapsulation key is 1,184 bytes; ciphertext is 1,088 bytes), which fits within standard TLS 1.3 ClientHello/ServerHello records without fragmentation in most deployments.
- **Hybrid Adoption**: IETF TLS and LAMPS profiles commonly pair ML-KEM-768 with X25519 during the transition period.
- **Snapshot Verification**: Primary PDF and HTML snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
