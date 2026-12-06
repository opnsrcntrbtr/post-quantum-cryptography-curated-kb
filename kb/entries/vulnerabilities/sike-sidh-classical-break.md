---
id: sike-sidh-classical-break
title: "Castryck-Decru Classical Break of SIKE/SIDH and Implications for Crypto-Agility"
domain: vulnerabilities
status: active
credibility_tier: T2
credibility_score: 90
as_of: "2026-12-06"
published_at: "2022-07-30"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - sike
  - sidh
  - isogeny
  - cryptanalysis
  - classical-break
  - crypto-agility
  - hybrid
sources:
  - url: "https://eprint.iacr.org/2022/975"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# Castryck-Decru Classical Break of SIKE/SIDH

## Summary

On **July 30, 2022**, Wouter Castryck and Thomas Decru (KU Leuven) published IACR ePrint 2022/975 (later published at EUROCRYPT 2023), demonstrating a polynomial-time **classical** key-recovery attack against **SIDH** (Supersingular Isogeny Diffie-Hellman) and its NIST Round 4 alternate KEM candidate **SIKE** (Supersingular Isogeny Key Encapsulation).

## Attack Mechanism

- **Torsion Point Leakage**: SIDH/SIKE published auxiliary torsion point images alongside public keys to enable Diffie-Hellman key agreement over non-commutative isogeny graphs.
- **Kani's Reducibility Criterion**: Using a "glue-and-split" strategy on products of elliptic curves and a known small endomorphism on the starting curve, the attack recovered the secret isogeny in polynomial time on classical hardware.
- **Practical Impact**: The proof-of-concept broke SIKEp434 (NIST Security Level 1) in roughly an hour on a standard laptop, prompting immediate deprecation of SIKE/SIDH from NIST Round 4 consideration.

## Architectural & Policy Impact

- **Hybrid PQC Motivation**: The sudden classical break of a mature Round 4 candidate reinforced European agency guidance (BSI TR-02102-1 and ANSSI) mandating hybrid classical-plus-PQC key establishment during transition.
- **Cryptographic Agility & Diversity**: Accelerated standardization of non-lattice backup KEMs (such as NIST HQC and ISO/IEC 18033-2 FrodoKEM) and machine-readable CBOM discovery to enable rapid algorithm replacement.
- **Snapshot Verification**: Primary IACR ePrint snapshot is queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
