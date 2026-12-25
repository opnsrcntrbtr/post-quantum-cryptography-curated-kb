---
id: cert-in-advisories
title: "Indian Computer Emergency Response Team (CERT-In) Advisories and Guidelines"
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
  - national-cyber-incident
  - draft
sources:
  - url: "https://www.cert-in.org.in/"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://www.rbi.org.in/notifications_rss.xml"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# Indian Computer Emergency Response Team (CERT-In) Advisories and Guidelines

## Summary

**CERT-In** (Indian Computer Emergency Response Team) is the national agency responsible for responding to computer security incidents, issuing advisories, and publishing cybersecurity guidelines for Indian organizations and critical-information-infrastructure sectors. CERT-In advisories and guidelines are directly relevant to post-quantum cryptography (PQC) readiness because they govern incident-response and cryptographic-controls posture for systems that process and store long-lived sensitive data (including financial, identity, and national-security records) exposed to harvest-now-decrypt-later (HNDL) risk.

## Regulatory Stance

- **National Cyber Incident Response**: CERT-In coordinates responses to cybersecurity incidents and issues advisories that may mandate or recommend specific cryptographic controls and algorithm agility for regulated Indian entities.
- **PQC Readiness Alignment**: CERT-In guidance complements RBI circulars and directions for the financial sector, supporting a unified Indian national posture on crypto-agility and PQC migration planning.
- **Related Source**: The `rbi-circulars-2026` entry tracks ten specific RBI circulars and directions issued during 2026, and `rbi-cert-in-pqc-readiness` tracks broader RBI/CERT-In PQC-readiness direction.

## Operational & Snapshot Notes

- **Snapshot Verification**: The CERT-In homepage HTML snapshot is queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
- **Status**: Held in `draft` until primary CERT-In advisories are fetched, SHA-256 archived in R2, and verbatim compliance clauses are verified in Phase 2.
