---
id: boringssl-aws-lc-pqc
title: "BoringSSL & AWS-LC Production Hybrid TLS 1.3 (X25519MLKEM768 & FIPS 140-3)"
domain: implementations
status: active
credibility_tier: T3
credibility_score: 75
as_of: "2026-12-06"
published_at: "2026-02-01"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - boringssl
  - aws-lc
  - x25519mlkem768
  - ml-kem
  - fips-140-3
  - tls-1-3
sources:
  - url: "https://github.com/aws/aws-lc"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://boringssl.googlesource.com/boringssl/"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# BoringSSL & AWS-LC Production Hybrid TLS 1.3

## Summary

**BoringSSL** (Google) and **AWS-LC** (Amazon's BoringSSL-derived cryptographic library) provide production-hardened implementations of NIST FIPS 203 **ML-KEM** and the **`X25519MLKEM768`** (`0x11EC` / `4588`) hybrid TLS 1.3 key exchange, with AWS-LC achieving **FIPS 140-3** validation for ML-KEM in **AWS-LC FIPS 3.0**.

## Implementation & FIPS Milestones

- **Upstream BoringSSL**: Transitioned from pre-standard `X25519Kyber768Draft00` to final FIPS 203 `ML-KEM-768` / `ML-KEM-1024` and `X25519MLKEM768` (`SSL_GROUP_X25519_MLKEM768`) in August 2024, placing the ML-KEM-768 share before the X25519 share on the wire per RFC 10024.
- **AWS-LC FIPS 3.0 & v1.68.0**: **AWS-LC FIPS 3.0** became the first cryptographic library to include ML-KEM within a FIPS 140-3 validation scope, and **AWS-LC v1.68.0** (February 2026) promoted `X25519MLKEM768` into the default TLS key-share set alongside `SecP256r1MLKEM768` (`0x11EB`) and `SecP384r1MLKEM1024` (`0x11ED`) for `libssl` and `s2n-tls`.
- **Wire Size Considerations**: `X25519MLKEM768` ClientHello key shares exceed 2 KB combined, requiring attention to TCP segmentation and middlebox MTU handling on legacy network paths.

## Operational & Snapshot Notes

- **Snapshot Verification**: Primary repository snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
