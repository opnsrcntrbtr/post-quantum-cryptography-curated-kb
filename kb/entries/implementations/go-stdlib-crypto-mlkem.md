---
id: go-stdlib-crypto-mlkem
title: "Go 1.24+ Standard Library crypto/mlkem & Default TLS 1.3 Hybrid Key Exchange"
domain: implementations
status: active
credibility_tier: T3
credibility_score: 75
as_of: "2026-12-06"
published_at: "2025-02-11"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - golang
  - crypto-mlkem
  - x25519mlkem768
  - tls-1-3
  - stdlib
sources:
  - url: "https://pkg.go.dev/crypto/mlkem"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://go.dev/doc/go1.24"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# Go 1.24+ Standard Library `crypto/mlkem` & TLS 1.3 Hybrid Support

## Summary

**Go 1.24** added the **`crypto/mlkem`** standard library package implementing NIST FIPS 203 (`ML-KEM-768` and `ML-KEM-1024`) and enabled **`X25519MLKEM768`** by default in `crypto/tls` for TLS 1.3 handshakes when `Config.CurvePreferences` is `nil`, replacing the experimental Go 1.23 `X25519Kyber768Draft00` support.

## Version Evolution (Go 1.24 – Go 1.26)

- **Go 1.24**: Introduced `crypto/mlkem` (`GenerateKey768`, `NewEncapsulationKey768`, `Encapsulate`, `Decapsulate`) and companion `crypto/mlkem/mlkemtest` for deterministic known-answer testing. `crypto/tls` enables `X25519MLKEM768` by default (opt-out via `GODEBUG=tlsmlkem=0`).
- **Go 1.25**: Added `ConnectionState.CurveID` to `crypto/tls` for programmatic inspection of negotiated key exchange groups and permitted `X25519MLKEM768` under Go's `crypto/fips140` FIPS 140-3 mode.
- **Go 1.26**: Expanded default TLS 1.3 post-quantum hybrid coverage to include **`SecP256r1MLKEM768`** and **`SecP384r1MLKEM1024`** alongside `X25519MLKEM768` (opt-out via `GODEBUG=tlssecpmlkem=0`).

## Operational & Snapshot Notes

- **Snapshot Verification**: Primary Go documentation snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
