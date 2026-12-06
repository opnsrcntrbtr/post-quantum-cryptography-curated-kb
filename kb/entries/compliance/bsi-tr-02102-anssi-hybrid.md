---
id: bsi-tr-02102-anssi-hybrid
title: "BSI TR-02102-1 & ANSSI Post-Quantum Hybrid Mandate"
domain: compliance
status: active
credibility_tier: T1
credibility_score: 95
as_of: "2026-12-06"
published_at: "2025-02-01"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - bsi
  - anssi
  - eu
  - hybrid-required
  - tr-02102
  - compliance
sources:
  - url: "https://www.bsi.bund.de/SharedDocs/Downloads/EN/BSI/Publications/TechGuidelines/TR02102/BSI-TR-02102-1.pdf"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "pdf"
  - url: "https://cyber.gouv.fr/en/publications/anssi-views-post-quantum-cryptography-transition"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# BSI TR-02102-1 & ANSSI Post-Quantum Hybrid Mandate

## Summary

European national cybersecurity authorities **BSI** (Germany, Technical Guideline **TR-02102-1**) and **ANSSI** (France) mandate **hybrid** post-quantum key establishment — combining a post-quantum KEM such as ML-KEM with a classical approved scheme (e.g., ECDH/X25519) — rather than standalone pure-PQC deployment during the transition period.

## Regulatory Stance

- **Mandatory Hybrid Key Establishment**: Under BSI TR-02102-1 and ANSSI PQC transition guidance, PQC key establishment must be deployed in a hybrid mode with a classical algorithm until confidence in PQC primitives matures.
- **Jurisdictional Divergence with NSA CNSA 2.0**: Unlike NSA CNSA 2.0 (which specifies pure ML-KEM-1024 without requiring a classical hybrid layer for National Security Systems), EU_BSI and EU_ANSSI require hybrid constructions for regulated deployments.

## Operational & Snapshot Notes

- **Snapshot Verification**: Primary BSI PDF and ANSSI HTML snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
