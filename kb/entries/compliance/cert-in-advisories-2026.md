---
id: cert-in-advisories-2026
title: "Indian Computer Emergency Response Team (CERT-In) Advisories & Guidelines"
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
  - cert-in
  - india
  - compliance
  - advisory
  - national-cyber
  - draft
sources:
  - url: "https://www.cert-in.org.in/"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# Indian Computer Emergency Response Team (CERT-In) Advisories & Guidelines

> **Status: DRAFT** — Held in `draft` status until the primary CERT-In advisories page is fetched, SHA-256 archived in R2, and verbatim compliance directives are verified in Phase 2.

## Scope

Tracks Indian national cyber incident advisories and cryptographic compliance directives from CERT-In (Indian Computer Emergency Response Team), including any post-quantum / cryptographic agility guidance relevant to critical information infrastructure.

## Source Watch Item

Discovered via the `cert-in-advisories` watch source (T1, `html_watch` adapter, daily poll cadence).

- **Item ID**: `cert-in-advisories:056383dd1ceb`
- **Source URL**: `https://www.cert-in.org.in/`
- **Domain**: compliance
- **Credibility tier**: T1 (national cybersecurity agency)
- **Priority**: urgent

## Next Verification Steps (Phase 2)

- Poll `cert-in-advisories` in `sources/registry.yaml`.
- Archive the CERT-In advisories HTML to R2 and record `sha256` before promoting status from `draft` to `active`.
- Extract verbatim cryptographic-compliance clauses as atomic claims in `kb/claims.jsonl`.
