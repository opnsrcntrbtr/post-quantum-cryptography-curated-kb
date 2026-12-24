---
id: anssi-pqc-position-paper
title: "ANSSI Follow-Up Position Paper on Post-Quantum Cryptography (EN)"
domain: migration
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
  - migration
  - hybrid
  - france
  - europe
sources:
  - url: "https://messervices.cyber.gouv.fr/guides/en-follow-position-paper-post-quantum-cryptography"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# ANSSI Follow-Up Position Paper on Post-Quantum Cryptography (EN)

> **Status: DRAFT** — Held in `draft` status until the primary ANSSI position paper is fetched, SHA-256 archived in R2, and verbatim compliance clauses are verified in Phase 2.

## Scope

Tracks the French National Cybersecurity Agency (ANSSI) follow-up position paper on post-quantum cryptography, which recommends hybridizing post-quantum algorithms with classical schemes during the transition phase so security is preserved if a PQC primitive fails.

## Source Watch Item

Discovered via the `anssi-pqc` watch source (T1, `html_watch` adapter, weekly poll cadence).

- **Item ID**: `anssi-pqc:b8bcd53e70da`
- **Source URL**: `https://messervices.cyber.gouv.fr/guides/en-follow-position-paper-post-quantum-cryptography`
- **Domain**: migration
- **Credibility tier**: T1 (national cybersecurity agency)
- **Priority**: urgent

## Next Verification Steps (Phase 2)

- Poll `anssi-pqc` in `sources/registry.yaml`.
- Archive the primary ANSSI position paper HTML to R2 and record `sha256` before promoting status from `draft` to `active`.
- Extract verbatim hybrid-transition clauses as atomic claims in `kb/claims.jsonl`.
