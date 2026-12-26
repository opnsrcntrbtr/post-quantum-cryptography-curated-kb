---
id: anssi-pqc-position-paper
title: "ANSSI Follow-up Position Paper on Post-Quantum Cryptography (EN)"
domain: compliance
status: draft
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
  - france
  - compliance
  - hybrid
sources:
  - url: "https://messervices.cyber.gouv.fr/guides/en-follow-position-paper-post-quantum-cryptography"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# ANSSI Follow-up Position Paper on Post-Quantum Cryptography (EN)

## Summary

The French national cybersecurity agency (ANSSI) published a follow-up position paper on Post-Quantum Cryptography (PQC) in English. ANSSI's guidance favors hybrid classical-PQC constructions during the transition phase so that security is preserved even if a PQC primitive fails, consistent with the hybrid-first migration posture described in the existing BSI TR-02102 / ANSSI hybrid entry.

## Scope

Tracks the ANSSI PQC position paper as a T1 national-regulator source under the `compliance` domain. The entry records the source URL and defers primary-document archival and verbatim clause verification to Phase 2.

## Next Verification Steps (Phase 2)

- Poll the `anssi-pqc` source in `sources/registry.yaml`.
- Archive the position-paper HTML to R2 and record `sha256` before promoting status from `draft` to `active`.
- Extract verbatim compliance clauses and add grounded `AtomicClaim` records with `quote_verified: true`.
