---
id: nist-fips-205-slh-dsa
title: "NIST FIPS 205: Stateless Hash-Based Digital Signature Standard (SLH-DSA)"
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
  - fips-205
  - slh-dsa
  - sphincs-plus
  - signatures
  - hash-based
sources:
  - url: "https://csrc.nist.gov/pubs/fips/205/final"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.205.pdf"
    sha256: "8ef34228276f3386d23cb0da8c14592b8cfb0db3358016bba64df7a004f8d13d"
    snapshot_status: "archived"
    r2_key: "sha256/8e/8ef34228276f3386d23cb0da8c14592b8cfb0db3358016bba64df7a004f8d13d.pdf"
    fetched_at: "2026-12-06T08:46:52.583878+00:00"
    doc_type: "pdf"
---

# NIST FIPS 205: SLH-DSA

## Summary

NIST FIPS 205 specifies the Stateless Hash-Based Digital Signature Algorithm (**SLH-DSA**), derived from SPHINCS+. Unlike ML-DSA (lattice-based), SLH-DSA relies solely on the security of underlying cryptographic hash functions (SHA-2 or SHAKE), providing cryptographic diversity as a conservative fallback if lattice assumptions are ever weakened.

## Parameter Families

- **12 parameter sets** across NIST security categories 1, 3, and 5 (`128`, `192`, `256`), instantiated with either `SHA2` or `SHAKE`, and tuned for small signature size (`s`) or fast signing (`f`).
- **Stateless operation**: Avoids the state-management hazards of stateful hash-based schemes (XMSS/LMS) in distributed signing environments.

## Operational & Migration Notes

- **Size & Latency Trade-off**: Signatures range from ~7.8 KB (`SLH-DSA-SHA2-128s`) to ~49.8 KB (`SLH-DSA-SHA2-256f`), making SLH-DSA best suited for root CAs, firmware/code signing, and long-lived artifacts rather than high-throughput TLS handshakes.
- **Snapshot Verification**: Primary PDF and HTML snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
