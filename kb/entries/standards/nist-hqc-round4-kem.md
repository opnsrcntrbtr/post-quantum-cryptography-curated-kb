---
id: nist-hqc-round4-kem
title: "NIST Round 4 Selection: Hamming Quasi-Cyclic (HQC) Backup KEM"
domain: standards
status: active
credibility_tier: T1
credibility_score: 95
as_of: "2026-12-06"
published_at: "2025-03-11"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - nist
  - hqc
  - code-based
  - kem
  - round-4
  - crypto-agility
sources:
  - url: "https://csrc.nist.gov/News/2025/hqc-selected-for-pqc-standardization"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# NIST Round 4 Selection: HQC Backup KEM

## Summary

On **March 11, 2025**, NIST selected **HQC (Hamming Quasi-Cyclic)** from the Round 4 PQC standardization candidates to be standardized as a general-purpose, code-based backup key-encapsulation mechanism alongside ML-KEM (FIPS 203).

## Cryptographic Diversity Rationale

- **Non-Lattice Backup**: HQC relies on the hardness of decoding random quasi-cyclic codes rather than structured lattice assumptions used by ML-KEM, mitigating systemic risk if a breakthrough weakens lattice cryptography.
- **Standardization Track**: HQC is designated for a dedicated NIST FIPS standard as a fallback KEM, complementing ML-KEM for primary deployments.

## Operational & Snapshot Notes

- **Snapshot Verification**: Primary NIST announcement snapshot is queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
