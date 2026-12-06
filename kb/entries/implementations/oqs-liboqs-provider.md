---
id: oqs-liboqs-provider
title: "Open Quantum Safe: liboqs & oqs-provider for OpenSSL 3+"
domain: implementations
status: active
credibility_tier: T3
credibility_score: 75
as_of: "2026-12-06"
published_at: "2026-01-01"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - open-quantum-safe
  - liboqs
  - oqs-provider
  - openssl
  - ml-kem
  - ml-dsa
  - hybrid
sources:
  - url: "https://github.com/open-quantum-safe/liboqs"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://github.com/open-quantum-safe/oqs-provider"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# Open Quantum Safe: liboqs & oqs-provider

## Summary

The **Open Quantum Safe (OQS)** project, hosted under the Linux Foundation's Post-Quantum Cryptography Alliance (PQCA), maintains **`liboqs`** (latest release **0.16.0**) as a C library of quantum-resistant algorithms and **`oqs-provider`** (latest release **0.12.0**) as a standalone OpenSSL 3+ provider module for TLS 1.3, X.509, and CMS prototyping and deployment.

## Architecture & Supported Algorithms

- **`liboqs` (v0.16.0)**: Supplies a unified C API, test harnesses, and optimized implementations for NIST-standardized **ML-KEM** (`mlkem512`, `mlkem768`, `mlkem1024`) and **ML-DSA** (`mldsa44`, `mldsa65`, `mldsa87`), alongside additional Round 4 and backup PQC candidates.
- **`oqs-provider` (v0.12.0)**: Exposes `liboqs` KEMs, signatures, and hybrid constructions (including `X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024`, and hybrid RSA/ECDSA+ML-DSA certificates) to OpenSSL 3.x applications.
- **OpenSSL 3.5+ Interoperability**: When loaded alongside OpenSSL 3.5+, recent `oqs-provider` releases automatically disable duplicate implementations of algorithms already provided natively by OpenSSL while retaining hybrid and non-FIPS-standard schemes. Legacy Round 3 Kyber and Dilithium names have been deprecated in favor of final FIPS 203/204 names.

## Operational & Snapshot Notes

- **Snapshot Verification**: Primary repository snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
