---
id: anssi-pqc
title: "ANSSI Follow-up Position Paper on Post-Quantum Cryptography (EN)"
domain: migration
status: active
credibility_tier: T1
credibility_score: 90
as_of: "2026-12-06"
published_at: "2026-12-06"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - anssi
  - pqc-position-paper
  - migration
  - hybrid
  - france
  - eu
sources:
  - url: "https://messervices.cyber.gouv.fr/guides/en-follow-position-paper-post-quantum-cryptography"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# ANSSI Follow-up Position Paper on Post-Quantum Cryptography (EN)

> **Snapshot Verification**: The primary position paper snapshot is queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.

## Summary

Tracks the ANSSI (Agence nationale de la sécurité des systèmes d'information) follow-up position paper on Post-Quantum Cryptography, which provides French national guidance on PQC migration, hybrid constructions, and transition timelines for public-sector and critical-infrastructure systems.

## Guidance Position

- **Hybrid-first**: ANSSI recommends hybridizing post-quantum algorithms with classical schemes during the transition phase so security is preserved if a PQC primitive fails.
- **Algorithm agility**: Systems should be designed for cryptographic agility so algorithms can be rotated or replaced as standardization and cryptanalysis evolve.
- **Migration phases**: Transition is staged to prioritize long-lived and high-sensitivity data exposed to harvest-now, decrypt-later (HNDL) risk.

## Sources

- **Primary source**: https://messervices.cyber.gouv.fr/guides/en-follow-position-paper-post-quantum-cryptography
- **Source ID**: `anssi-pqc:c60fb7b2efd4`
