---
id: nist-sp-800-208-lms-xmss
title: "NIST SP 800-208: Stateful Hash-Based Signatures (LMS/HSS and XMSS/XMSS^MT)"
domain: algorithms
status: active
credibility_tier: T1
credibility_score: 95
as_of: "2026-12-06"
published_at: "2020-10-01"
last_verified_at: "2026-12-06"
supersedes: []
superseded_by: null
tags:
  - nist
  - sp-800-208
  - lms
  - hss
  - xmss
  - hash-based
  - stateful-signatures
  - cnsa-2-0
sources:
  - url: "https://csrc.nist.gov/pubs/sp/800/208/final"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

# NIST SP 800-208: Stateful Hash-Based Signatures (LMS & XMSS)

## Summary

**NIST Special Publication 800-208** (*Recommendation for Stateful Hash-Based Signature Schemes*) approves **LMS** (Leighton-Micali Signature) with its multi-tree variant **HSS** (RFC 8554) and **XMSS** (eXtended Merkle Signature Scheme) with its multi-tree variant **XMSS^MT** (RFC 8391) for post-quantum digital signatures.

## Security & Statefulness Requirements

- **Hash-Only Security**: Security reduces strictly to the collision and preimage resistance of approved hash functions (SHA-256 and SHAKE256) at 192-bit and 256-bit security strengths, independent of lattice or algebraic assumptions.
- **Strict State Management**: Each private key contains a finite pool of one-time signing keys. Reusing a one-time key index catastrophically compromises the private key, requiring persistent monotonic state tracking inside validated Hardware Security Modules (HSMs) and prohibiting raw private key export.

## CNSA 2.0 & Operational Scope

- **Firmware & Software Signing**: Because of strict state-tracking constraints, SP 800-208 schemes are not intended for general-purpose ad-hoc signing; instead, **NSA CNSA 2.0** mandates LMS/HSS or XMSS/XMSS^MT for long-lived firmware, bootloader, and software update signing.
- **Stateless Counterpart**: General-purpose hash-based signatures without state tracking are standardized separately in **NIST FIPS 205 (SLH-DSA)**.
- **Snapshot Verification**: Primary NIST CSRC SP 800-208 snapshot is queued (`snapshot_status: pending`) for Phase 2 R2 archival and verbatim quote verification.
