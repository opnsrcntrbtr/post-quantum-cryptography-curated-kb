---
id: nist-fips-204-ml-dsa
title: "NIST FIPS 204: Module-Lattice-Based Digital Signature Standard (ML-DSA)"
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
  - fips-204
  - ml-dsa
  - dilithium
  - signatures
  - lattice
sources:
  - url: "https://csrc.nist.gov/pubs/fips/204/final"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.204.pdf"
    sha256: "57239b9f84c03227eda3ca0991204dc7764c79af9ce2e6824eda774918d46b6b"
    snapshot_status: "archived"
    r2_key: "sha256/57/57239b9f84c03227eda3ca0991204dc7764c79af9ce2e6824eda774918d46b6b.pdf"
    fetched_at: "2026-12-06T08:46:48.557589+00:00"
    doc_type: "pdf"
---

# NIST FIPS 204: ML-DSA

## Summary

NIST FIPS 204 specifies the Module-Lattice-Based Digital Signature Algorithm (**ML-DSA**), derived from CRYSTALS-Dilithium. It serves as NIST's primary general-purpose post-quantum digital signature standard for authentication, code signing, and X.509 PKI.

## Parameter Sets

- **ML-DSA-44**: NIST security category 2.
- **ML-DSA-65**: NIST security category 3; balanced default for general PKI and TLS authentication.
- **ML-DSA-87**: NIST security category 5; selected for NSA CNSA 2.0 software, firmware, and certificate signing.

## Operational & Migration Notes

- **Signature & Key Sizes**: ML-DSA-65 public key is 1,952 bytes and signature is 3,309 bytes — substantially larger than ECDSA P-256 (64-byte signature), requiring attention to certificate chain size and handshake latency.
- **Deterministic & Hedged Signing**: FIPS 204 defines both pure ML-DSA and HashML-DSA (pre-hash) variants with optional context strings.
- **Snapshot Verification**: Primary PDF and HTML snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
