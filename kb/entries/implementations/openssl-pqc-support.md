---
id: openssl-pqc-support
title: "OpenSSL 3.5+ Native Post-Quantum Cryptography (ML-KEM, ML-DSA, SLH-DSA & TLS 1.3)"
domain: implementations
status: active
credibility_tier: T3
credibility_score: 75
as_of: "2026-12-06"
published_at: "2025-04-08"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - openssl
  - openssl-3-5
  - ml-kem
  - ml-dsa
  - slh-dsa
  - x25519mlkem768
  - tls-1-3
sources:
  - url: "https://github.com/openssl/openssl/releases"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "github_release"
  - url: "https://openssl-library.org/news/openssl-3.5-final-release/"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# OpenSSL 3.5+ Native Post-Quantum Cryptography Support

## Summary

**OpenSSL 3.5** (released April 8, 2025 as a Long Term Support release maintained through April 2030) introduced native, built-in implementations of NIST-standardized post-quantum algorithms—**ML-KEM** (FIPS 203), **ML-DSA** (FIPS 204), and **SLH-DSA** (FIPS 205)—within both its default and FIPS providers, eliminating the need for external out-of-tree providers for core NIST PQC primitives.

## Implemented Algorithms & TLS 1.3 Defaults

- **ML-KEM (FIPS 203)**: Native support for `ML-KEM-512`, `ML-KEM-768`, and `ML-KEM-1024` via standard `EVP_KEM` APIs (`EVP_PKEY_encapsulate` / `EVP_PKEY_decapsulate`) and CLI tooling (`openssl genpkey -algorithm ML-KEM-768`).
- **ML-DSA (FIPS 204) & SLH-DSA (FIPS 205)**: Native signing and verification across standardized parameter sets in both default and FIPS-aligned provider configurations.
- **Default TLS 1.3 Hybrid Key Exchange**: OpenSSL 3.5+ configures **`X25519MLKEM768`** (RFC 10024, NamedGroup `0x11EC`) as the preferred default TLS 1.3 key share, enabling zero-configuration hybrid post-quantum key establishment between OpenSSL 3.5+ peers.
- **OpenSSL 3.6+**: Builds on the 3.5 provider architecture with lattice performance optimizations and expanded hardware-acceleration support.

## Operational & Snapshot Notes

- **Snapshot Verification**: Primary release and documentation snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
