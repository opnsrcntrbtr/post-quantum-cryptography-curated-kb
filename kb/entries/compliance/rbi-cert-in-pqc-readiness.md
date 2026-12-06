---
id: rbi-cert-in-pqc-readiness
title: "RBI & CERT-In Post-Quantum Cryptography Readiness Tracking (Draft)"
domain: compliance
status: draft
credibility_tier: T1
credibility_score: 80
as_of: "2026-12-06"
published_at: "2026-12-06"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - rbi
  - cert-in
  - india
  - compliance
  - banking
  - draft
sources:
  - url: "https://www.rbi.org.in/notifications_rss.xml"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://www.cert-in.org.in/"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# RBI & CERT-In PQC Readiness Tracking (Draft)

> **Status: DRAFT** — Held in `draft` status until primary RBI circulars and CERT-In advisories are fetched, SHA-256 archived in R2, and verbatim compliance clauses are verified in Phase 2.

## Scope

Tracks Indian financial-sector and national critical-infrastructure directives from the **Reserve Bank of India (RBI)** and **CERT-In** regarding:

1. Cryptographic inventory and crypto-agility requirements for regulated entities (banks, NBFCs, payment system operators).
2. Harvest-Now, Decrypt-Later (HNDL) risk mitigation for long-lived financial and identity data.
3. Alignment with NIST FIPS 203/204/205 and global financial regulatory roadmaps (e.g., ENISA/DORA, MAS, FSB).

## Next Verification Steps (Phase 2)

- Poll `rbi-circulars` and `cert-in-advisories` in `sources/registry.yaml`.
- Archive primary circular PDFs/HTML to R2 and record `sha256` before promoting status from `draft` to `active`.
