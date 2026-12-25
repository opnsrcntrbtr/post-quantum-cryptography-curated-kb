---
id: anssi-pqc
title: "ANSSI Post-Quantum Cryptography Position Papers"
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
  - pqc
  - position-paper
  - migration
  - hybrid
  - france
  - eu
sources:
  - url: "https://cyber.gouv.fr/en/publications/follow-position-paper-post-quantum-cryptography"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# ANSSI Post-Quantum Cryptography Position Papers

## Summary

France's Agence nationale de la sécurité des systèmes d'information (**ANSSI**) publishes post-quantum cryptography position papers guiding public and private-sector migration to quantum-resistant algorithms. ANSSI's guidance emphasizes a hybrid-first transition: post-quantum algorithms should be combined with classical schemes during the transition period so that overall security is preserved even if a PQC primitive is later found to be weak.

## Guidance Position

- **Hybrid-first**: ANSSI recommends hybridizing post-quantum algorithms with classical schemes during the transition phase rather than deploying pure post-quantum constructions standalone.
- **Algorithm agility**: Systems should be designed for cryptographic agility so algorithms can be rotated or replaced as standardization and cryptanalysis evolve.
- **Migration phases**: Transition is staged to prioritize long-lived and high-sensitivity data exposed to harvest-now, decrypt-later (HNDL) risk.

## Sources

- Primary: [ANSSI Post-Quantum Cryptography Position Papers](https://cyber.gouv.fr/en/publications/follow-position-paper-post-quantum-cryptography)

> **Snapshot Verification**: The primary HTML snapshot is queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
