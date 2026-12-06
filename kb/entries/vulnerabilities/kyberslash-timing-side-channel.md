---
id: kyberslash-timing-side-channel
title: "KyberSlash: Secret-Dependent Division Timing Side-Channels in Pre-FIPS-203 Kyber Implementations"
domain: vulnerabilities
status: active
credibility_tier: T3
credibility_score: 90
as_of: "2026-12-06"
published_at: "2023-12-01"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - kyber
  - ml-kem
  - side-channel
  - timing-attack
  - kyberslash
  - constant-time
sources:
  - url: "https://kyberslash.cr.yp.to/"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
  - url: "https://github.com/pq-crystals/kyber"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# KyberSlash: Division Timing Side-Channels in Kyber Implementations

## Summary

**KyberSlash** (KyberSlash1 and KyberSlash2) is a pair of timing side-channel vulnerabilities disclosed in December 2023 affecting multiple pre-FIPS-203 software implementations of CRYSTALS-Kyber. The vulnerabilities stem from non-constant-time integer division instructions operating on secret-dependent numerators during decapsulation, not from a mathematical weakness in Kyber or ML-KEM (FIPS 203).

## Vulnerability Mechanics

- **KyberSlash1**: Occurred in message decoding (`poly_tomsg`) during PKE decryption inside KEM decapsulation, leaking secret key bits via variable-cycle hardware `div` instructions on CPUs such as ARM Cortex-M4 and Cortex-A7.
- **KyberSlash2**: Occurred in ciphertext compression (`poly_compress` and `polyvec_compress`) during the re-encryption step of Fujisaki-Okamoto decapsulation, yielding larger timing signals that enabled faster secret-key recovery.
- **Root Cause**: Compilers emitted variable-time division instructions when dividing secret-dependent values by the Kyber modulus (`KYBER_Q = 3329`) or compression scaling factors.

## Remediation & Impact on ML-KEM (FIPS 203)

- Upstream reference implementations (`pq-crystals/kyber`) and downstream libraries (e.g., PQClean, `liboqs`) patched the division routines using constant-time shift-and-multiply Barrett/Montgomery arithmetic.
- FIPS 203 (ML-KEM) implementations are verified against dynamic constant-time analysis tooling (e.g., Valgrind taint checking) to ensure no secret-dependent branches or variable-time division instructions remain.
- **Snapshot Verification**: Primary advisory and repository snapshots are queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
