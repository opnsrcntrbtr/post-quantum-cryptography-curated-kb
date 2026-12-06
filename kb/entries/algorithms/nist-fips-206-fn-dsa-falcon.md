---
id: nist-fips-206-fn-dsa-falcon
title: "NIST FIPS 206 (Draft): FFT over NTRU-Lattice-Based Digital Signature Algorithm (FN-DSA / FALCON)"
domain: algorithms
status: draft
credibility_tier: T1
credibility_score: 85
as_of: "2026-12-06"
published_at: "2025-08-29"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - nist
  - fips-206
  - fn-dsa
  - falcon
  - ntru
  - signatures
  - draft
sources:
  - url: "https://csrc.nist.gov/projects/post-quantum-cryptography/post-quantum-cryptography-standardization"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# NIST FIPS 206 (Draft): FN-DSA (FALCON)

## Summary

**NIST FIPS 206** specifies **FN-DSA** (Fast-Fourier Transform over NTRU-Lattice-Based Digital Signature Algorithm), derived from the **FALCON** submission to the NIST Post-Quantum Cryptography Standardization process. Unlike FIPS 203 (ML-KEM), FIPS 204 (ML-DSA), and FIPS 205 (SLH-DSA), which were finalized in August 2024, FIPS 206 remains in **draft** status as of December 2026.

## Algorithmic Characteristics

- **Compact Signatures & Keys**: FN-DSA produces significantly smaller public keys and signatures than ML-DSA (FIPS 204) and SLH-DSA (FIPS 205), making it attractive for bandwidth-constrained protocols, IoT devices, and COSE/JOSE token profiles (`draft-ietf-cose-falcon`).
- **Mathematical Basis**: Relies on NTRU lattices with Fast-Fourier Transform (FFT) Gaussian sampling over trapdoor bases.

## Standardization & Implementation Notes

- **Fixed-Point Arithmetic Transition**: A primary reason for the extended FIPS 206 drafting timeline is eliminating cross-platform floating-point rounding discrepancies in Known Answer Tests (KATs) and hardening Gaussian samplers against side-channel leakage, with recent revisions moving toward deterministic fixed-point formats (such as 32.32 and 64.64 representations).
- **Snapshot Verification**: Primary NIST CSRC standardization snapshot is queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
