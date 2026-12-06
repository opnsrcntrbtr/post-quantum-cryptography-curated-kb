---
id: frodokem-classic-mceliece
title: "FrodoKEM and Classic McEliece: Conservative PQC Alternatives in ISO/IEC 18033-2 and European Guidance"
domain: algorithms
status: active
credibility_tier: T1
credibility_score: 92
as_of: "2026-12-06"
published_at: "2026-06-01"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - frodokem
  - classic-mceliece
  - iso-18033-2
  - bsi
  - anssi
  - lwe
  - code-based
  - conservative-pqc
sources:
  - url: "https://frodokem.org/"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://classic.mceliece.org/"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://www.bsi.bund.de/SharedDocs/Downloads/EN/BSI/Publications/TechGuidelines/TR02102/BSI-TR-02102-1.pdf"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "pdf"
---

# FrodoKEM and Classic McEliece: Conservative PQC Alternatives

## Summary

**FrodoKEM** and **Classic McEliece** are conservative post-quantum key-encapsulation mechanisms (KEMs) standardized internationally in **ISO/IEC 18033-2:2006/Amd 2:2026** (published June 2026) alongside ML-KEM. They provide mathematical diversity for high-assurance and European regulatory deployments that seek alternatives to structured module lattices.

## Algorithmic Profiles

- **FrodoKEM**: Built on unstructured Learning with Errors (LWE) over generic integer lattices, avoiding the ring/module algebraic structure used by ML-KEM (FIPS 203). It trades larger public keys and ciphertexts for conservative security assumptions and is supported in `liboqs` and `oqs-provider`.
- **Classic McEliece**: A code-based KEM rooted in binary Goppa error-correcting codes (1978), offering tiny ciphertexts and decades of cryptanalytic scrutiny at the cost of very large public keys (hundreds of kilobytes to over 1 MB).

## BSI & ANSSI Evaluation Status

- **BSI & ANSSI Hybrid Guidance**: Both BSI and ANSSI emphasize conservative fallback options and hybrid classical-plus-PQC constructions.
- **BSI TR-02102-1 Update on Classic McEliece**: While BSI previously listed Classic McEliece for hybrid use, recent BSI TR-02102-1 guidance advises against using Classic McEliece for new developments following advances in code-based structural cryptanalysis, while continuing to recognize FrodoKEM as a conservative LWE alternative.
- **Snapshot Verification**: Primary FrodoKEM, Classic McEliece, and BSI TR-02102-1 snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
