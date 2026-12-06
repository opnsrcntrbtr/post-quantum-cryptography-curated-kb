---
id: ietf-rfc-10042-ssh-mlkem
title: "IETF RFC 10042: Hybrid ML-KEM Key Exchange for SSH (mlkem768x25519-sha256)"
domain: standards
status: active
credibility_tier: T1
credibility_score: 95
as_of: "2026-12-06"
published_at: "2026-07-01"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - ietf
  - rfc-10042
  - ssh
  - mlkem768x25519-sha256
  - ml-kem
  - hybrid
sources:
  - url: "https://www.rfc-editor.org/rfc/rfc10042.txt"
    sha256: "c874dfaa7414d90123c398c7a0575ed922f0d01131c0ed79edee146c33ac539c"
    snapshot_status: "archived"
    r2_key: "sha256/c8/c874dfaa7414d90123c398c7a0575ed922f0d01131c0ed79edee146c33ac539c.txt"
    fetched_at: "2026-12-06T08:29:24.999083+00:00"
    doc_type: "rfc_txt"
---

# IETF RFC 10042: Hybrid Key Exchange in SSH

## Summary

**IETF RFC 10042** defines hybrid post-quantum key exchange methods for the Secure Shell (SSH) transport layer protocol, led by **`mlkem768x25519-sha256`**.

## Key Exchange Specification

- **Method Name**: `mlkem768x25519-sha256` pairs ML-KEM-768 (FIPS 203) with X25519 and derives the SSH session keys via SHA-256.
- **Hybrid Security Model**: Protects SSH sessions against Harvest-Now, Decrypt-Later (HNDL) attacks while retaining classical X25519 security during the PQC transition.

## Operational & Snapshot Notes

- **Snapshot Verification**: Primary RFC text snapshot is queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
