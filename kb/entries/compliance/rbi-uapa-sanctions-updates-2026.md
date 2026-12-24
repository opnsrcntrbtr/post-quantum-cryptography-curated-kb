---
id: rbi-uapa-sanctions-updates-2026
title: "RBI Section 51A UAPA Sanctions List Updates, 2026 (UNSC Taliban & ISIL Da'esh Al-Qaida)"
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
  - rbi
  - india
  - compliance
  - sanctions
  - uapa
  - unsc
  - circular
  - draft
sources:
  - url: "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13749&Mode=0"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13748&Mode=0"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13747&Mode=0"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# RBI Section 51A UAPA Sanctions List Updates, 2026

> **Status: DRAFT** — Held in `draft` status until the primary RBI circular PDFs/HTML are fetched, SHA-256 archived in R2, and verbatim compliance clauses are verified in Phase 2.

## Scope

Tracks Reserve Bank of India (RBI) directives implementing Section 51A of the Unlawful Activities (Prevention) Act, 1967, regarding updates to UN Security Council sanctions lists:

1. **Taliban Sanctions List** — Amendment of 05 Entries (Id=13749).
2. **ISIL (Da'esh) & Al-Qaida Sanctions List** — Amendment of 03 Entries (Id=13748).
3. **ISIL (Da'esh) & Al-Qaida Sanctions List** — Removal of 03 Entries (Id=13747).

## Source Watch Items

Discovered via the `rbi-circulars` watch source (T1, `rss` adapter, daily poll cadence).

- **Item IDs**: `rbi-circulars:408606cd68bc`, `rbi-circulars:13b1dc8576fb`, `rbi-circulars:05b1df2df743`
- **Source URL**: `https://www.rbi.org.in/notifications_rss.xml`
- **Domain**: compliance
- **Credibility tier**: T1 (financial sector regulator)
- **Priority**: urgent

## Next Verification Steps (Phase 2)

- Poll `rbi-circulars` in `sources/registry.yaml`.
- Archive primary circular PDFs/HTML to R2 and record `sha256` before promoting status from `draft` to `active`.
- Extract verbatim compliance clauses as atomic claims in `kb/claims.jsonl`.
