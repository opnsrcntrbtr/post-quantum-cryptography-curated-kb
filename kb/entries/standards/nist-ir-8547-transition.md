---
id: nist-ir-8547-transition
title: "NIST IR 8547: Transition to Post-Quantum Cryptography Standards"
domain: standards
status: active
credibility_tier: T1
credibility_score: 95
as_of: "2026-12-06"
published_at: "2024-11-12"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - nist
  - ir-8547
  - migration-timeline
  - deprecation
  - hybrid
  - compliance
sources:
  - url: "https://csrc.nist.gov/pubs/ir/8547/ipd"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://nvlpubs.nist.gov/nistpubs/ir/2024/NIST.IR.8547.ipd.pdf"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "pdf"
---

# NIST IR 8547: Transition to Post-Quantum Cryptography Standards

## Summary

NIST Interagency Report **NIST IR 8547** establishes the federal transition timeline away from quantum-vulnerable public-key cryptography (RSA, ECDSA, EdDSA, and Diffie-Hellman/ECDH) toward NIST-standardized post-quantum algorithms (FIPS 203, FIPS 204, FIPS 205).

## Key Transition Deadlines

- **2030-12-31 (Deprecation)**: Quantum-vulnerable public-key algorithms (RSA, ECDSA, EdDSA, DH, ECDH) are deprecated after December 31, 2030.
- **2035-12-31 (Disallowance)**: Quantum-vulnerable public-key algorithms are disallowed after December 31, 2035.
- **Hybrid Transition**: NIST permits hybrid key establishment and dual-signature constructions during the migration window when validated according to SP 800-56C / SP 800-227 guidance.

## Operational & Snapshot Notes

- **Snapshot Verification**: Primary PDF and HTML snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
