---
id: cert-in-pqc-advisories-tracking
title: "CERT-In Post-Quantum Cryptography Advisories and Guidelines Tracking"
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
  - advisories
  - cyber-emergency-response
sources:
  - url: "https://www.cert-in.org.in/"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# CERT-In Post-Quantum Cryptography Advisories and Guidelines Tracking

## Summary

The Indian Computer Emergency Response Team (CERT-In) publishes national cyber incident advisories and cryptographic compliance directives. The CERT-In homepage and advisory corpus are tracked as a T1 national-regulator source under the `compliance` domain.

## Scope

Tracks the CERT-In advisories entry pending primary-document archival and verbatim compliance-clause verification in Phase 2. The source URL is recorded with `snapshot_status: pending` and no invented `sha256`/`r2_key`.

## Next Verification Steps (Phase 2)

- Poll the `cert-in-advisories` source in `sources/registry.yaml`.
- Archive the CERT-In homepage/advisory corpus to R2 and record `sha256` before promoting status from `draft` to `active`.
- Extract verbatim advisory clauses and add grounded `AtomicClaim` records.
