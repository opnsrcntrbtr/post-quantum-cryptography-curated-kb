---
id: nsa-cnsa-2-0
title: "NSA Commercial National Security Algorithm Suite 2.0 (CNSA 2.0)"
domain: standards
status: active
credibility_tier: T1
credibility_score: 95
as_of: "2026-12-06"
published_at: "2022-09-07"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - nsa
  - cnsa-2-0
  - compliance
  - migration-timeline
  - ml-kem-1024
  - ml-dsa-87
sources:
  - url: "https://www.nsa.gov/Cybersecurity/Post-Quantum-Cybersecurity-Resources/"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://media.defense.gov/2022/Sep/07/2003071834/-1/-1/0/CSA_CNSA_2.0_ALGORITHMS_.PDF"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "pdf"
---

# NSA CNSA 2.0

## Summary

The U.S. National Security Agency (NSA) Commercial National Security Algorithm Suite 2.0 (**CNSA 2.0**) defines the quantum-resistant cryptographic algorithms and transition deadlines for National Security Systems (NSS), and serves as an influential benchmark for regulated enterprise PQC roadmaps.

- **Primary source**: https://www.nsa.gov/Cybersecurity/Post-Quantum-Cybersecurity-Resources/
- **Source ID**: `nsa-cnsa-2-0:8f1ec1d98b62`

## Approved Algorithm Suite

- **Symmetric & Hashing**: AES-256, SHA-384, SHA-512.
- **Key Establishment**: ML-KEM-1024 (FIPS 203).
- **Digital Signatures**: ML-DSA-87 (FIPS 204); LMS and XMSS (NIST SP 800-208) for software/firmware signing.

## Key Transition Milestones

- **Software & Firmware Signing**: Transition initiated immediately; CNSA 2.0 preferred/exclusive targets ramp through 2025–2030.
- **Networking & Web Browsers/Servers**: Support for CNSA 2.0 algorithms targeted by 2025–2026, with exclusive use by 2030–2033 depending on system class.
- **Full NSS Transition**: Complete transition away from classical public-key algorithms (RSA, ECDH, ECDSA, DH) targeted by 2035.
- **Snapshot Verification**: Primary PDF and HTML snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
