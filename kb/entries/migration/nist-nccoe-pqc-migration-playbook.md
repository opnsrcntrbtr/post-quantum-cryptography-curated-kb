---
id: nist-nccoe-pqc-migration-playbook
title: "NIST NCCoE SP 1800-38: Migration to Post-Quantum Cryptography & CBOM Discovery"
domain: migration
status: active
credibility_tier: T1
credibility_score: 90
as_of: "2026-12-06"
published_at: "2025-01-01"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - nist
  - nccoe
  - sp-1800-38
  - cbom
  - crypto-discovery
  - migration
sources:
  - url: "https://www.nccoe.nist.gov/step-by-step-implementation/migration-post-quantum-cryptography"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# NIST NCCoE SP 1800-38: Migration to Post-Quantum Cryptography

## Summary

**NIST Special Publication (SP) 1800-38** (*Migration to Post-Quantum Cryptography*), developed by the NIST National Cybersecurity Center of Excellence (NCCoE), provides an enterprise practice guide for discovering quantum-vulnerable cryptography, building a **Cryptographic Bill of Materials (CBOM)**, and executing a phased, risk-based migration to NIST PQC standards.

## Practice Guide Volumes & Migration Playbook

- **SP 1800-38A (Executive Summary)**: Frames the business case for immediate PQC planning, addressing "harvest now, decrypt later" (HNDL) exposure and legacy lack of cryptographic agility.
- **SP 1800-38B (Quantum Readiness: Cryptographic Discovery)**: Defines architectures and test plans for automated **static** (source/binary scanning) and **dynamic/runtime** (network/TLS handshake) cryptographic discovery to generate machine-readable **CBOM** inventories (commonly represented via OWASP CycloneDX cryptographic schemas).
- **SP 1800-38C (Interoperability & Performance Testing)**: Documents lab methodologies for validating PQC algorithm integration, handshake latency, and protocol compatibility across TLS, SSH, and PKI stacks prior to production rollout.

## Operational & Snapshot Notes

- **Snapshot Verification**: Primary NCCoE practice guide snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
