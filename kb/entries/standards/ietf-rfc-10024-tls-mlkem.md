---
id: ietf-rfc-10024-tls-mlkem
title: "IETF RFC 10024: Hybrid ECDHE-MLKEM Key Exchange for TLS 1.3 (X25519MLKEM768)"
domain: standards
status: active
credibility_tier: T1
credibility_score: 95
as_of: "2026-12-06"
published_at: "2026-06-01"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - ietf
  - rfc-10024
  - tls-1-3
  - x25519mlkem768
  - ml-kem
  - hybrid
sources:
  - url: "https://www.rfc-editor.org/rfc/rfc10024.txt"
    sha256: "5efcfacef53549ec4ff57450dfec28085b34cf3f34d829c541c0ddbe19230dfe"
    snapshot_status: "archived"
    r2_key: "sha256/5e/5efcfacef53549ec4ff57450dfec28085b34cf3f34d829c541c0ddbe19230dfe.txt"
    fetched_at: "2026-12-06T08:29:24.335876+00:00"
    doc_type: "rfc_txt"
---

# IETF RFC 10024: Hybrid Key Exchange in TLS 1.3

## Summary

**IETF RFC 10024** specifies hybrid post-quantum key exchange groups for TLS 1.3 combining classical ECDHE with ML-KEM (FIPS 203), including the primary **`X25519MLKEM768`** named group.

## Wire Parameters & Protocol Details

- **NamedGroup Code Point**: `X25519MLKEM768` is assigned TLS NamedGroup identifier **`0x11EC`**.
- **Hybrid Construction**: Combines X25519 (32-byte share) with ML-KEM-768 (1,184-byte encapsulation key / 1,088-byte ciphertext) and concatenates the shared secrets directly into the TLS 1.3 key schedule.
- **Transition Role**: Permits hybrid key establishment in TLS 1.3 so confidentiality holds as long as either X25519 or ML-KEM-768 remains unbroken.

## Operational & Snapshot Notes

- **Snapshot Verification**: Primary RFC text snapshot is queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
