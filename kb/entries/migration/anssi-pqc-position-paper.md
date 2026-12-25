---
id: anssi-pqc-position-paper
title: "ANSSI Follow-up Position Paper on Post-Quantum Cryptography (EN)"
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
  - eu
  - france
  - hybrid-required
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

The French national cybersecurity agency **ANSSI** (Agence nationale de la sécurité des systèmes d'information) published a follow-up position paper on Post-Quantum Cryptography (PQC) setting out its recommended transition posture for French systems and operators. The guidance aligns with the broader European national-cybersecurity stance (alongside Germany's BSI TR-02102-1) that **hybrid** post-quantum key establishment — combining a PQC KEM such as ML-KEM with a classical approved scheme — should be used during the migration period rather than standalone pure-PQC deployment.

## Regulatory Stance

- **Hybrid Key Establishment Recommended**: ANSSI recommends hybridizing post-quantum algorithms with classical schemes during the transition phase so security is preserved if a PQC primitive fails.
- **Cryptographic Agility**: Operators should retain the ability to switch algorithms and key exchange mechanisms as PQC standards mature and as NIST FIPS 203/204/205 are adopted.
- **Jurisdictional Divergence with NSA CNSA 2.0**: Unlike NSA CNSA 2.0 (which specifies pure ML-KEM-1024 without requiring a classical hybrid layer for National Security Systems), EU_ANSSI and EU_BSI require or strongly recommend hybrid constructions for regulated deployments.

## Operational & Snapshot Notes

- **Snapshot Verification**: The ANSSI position-paper HTML snapshot is queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
- **Related Source**: The `rbi-cert-in-pqc-readiness` draft entry tracks Indian RBI and CERT-In directives alongside this European guidance.
