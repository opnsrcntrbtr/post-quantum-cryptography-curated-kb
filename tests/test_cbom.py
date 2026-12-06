"""Tests for the CycloneDX 1.6+ CBOM PQC readiness analyzer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pqc_kb.cbom import (
    CBOMAnalysisReport,
    analyze_cbom_dict,
    analyze_cbom_file,
)
from pqc_kb.cbom.analyzer import load_cbom_rules

ROOT = Path(__file__).resolve().parent.parent


def _cyclonedx_cbom(components: list[dict[str, object]]) -> dict[str, object]:
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "components": components,
    }


def test_cbom_rules_reference_valid_kb_entries() -> None:
    rules = load_cbom_rules(ROOT)
    existing_ids = {
        p.stem for p in (ROOT / "kb" / "entries").rglob("*.md")
    }
    for alg, rule in rules.algorithms.items():
        for entry_id in rule.kb_entry_ids:
            assert entry_id in existing_ids, f"{alg} references missing KB entry {entry_id}"


def test_classical_vulnerable_cbom_across_profiles() -> None:
    cbom = _cyclonedx_cbom(
        [
            {
                "type": "library",
                "name": "openssl",
                "version": "3.0.13",
            },
            {
                "type": "cryptographic-asset",
                "name": "RSA-2048",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {
                        "primitive": "pke",
                        "parameterSetIdentifier": "2048",
                    },
                },
            },
            {
                "type": "cryptographic-asset",
                "name": "ECDSA-P256",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "signature"},
                },
            },
            {
                "type": "cryptographic-asset",
                "name": "SHA-1",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "hash"},
                },
            },
            {
                "type": "cryptographic-asset",
                "name": "AES-128-CBC",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "block-cipher"},
                },
            },
        ]
    )

    nist_report = analyze_cbom_dict(cbom, root=ROOT, profile="nist_ir_8547")
    assert isinstance(nist_report, CBOMAnalysisReport)
    assert nist_report.total_crypto_assets == 4
    assert nist_report.quantum_safe_count == 0
    assert nist_report.vulnerable_count == 4
    # Only AES-128 is approved_symmetric_hash under NIST IR 8547 -> 1/4 = 25
    assert nist_report.readiness_score == 25
    assert len(nist_report.recommended_actions) == 3

    cnsa_report = analyze_cbom_dict(cbom, root=ROOT, profile="nsa_cnsa_2_0")
    assert cnsa_report.readiness_score == 0
    assert all(not f.compliant for f in cnsa_report.findings)

    bsi_report = analyze_cbom_dict(cbom, root=ROOT, profile="eu_bsi_hybrid")
    assert bsi_report.readiness_score == 25

    rbi_report = analyze_cbom_dict(cbom, root=ROOT, profile="in_rbi_readiness")
    assert rbi_report.readiness_score == 25
    assert all("rbi-cert-in-pqc-readiness" in f.kb_entry_ids for f in rbi_report.findings)


def test_hybrid_compliant_cbom_under_bsi_and_nist() -> None:
    cbom = _cyclonedx_cbom(
        [
            {
                "type": "cryptographic-asset",
                "name": "X25519MLKEM768",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "kem"},
                },
            },
            {
                "type": "cryptographic-asset",
                "name": "mlkem768x25519-sha256",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "key-agree"},
                },
            },
            {
                "type": "cryptographic-asset",
                "name": "AES-256-GCM",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "ae"},
                },
            },
            {
                "type": "cryptographic-asset",
                "name": "SHA-384",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "hash"},
                },
            },
        ]
    )

    bsi = analyze_cbom_dict(cbom, root=ROOT, profile="eu_bsi_hybrid")
    assert bsi.total_crypto_assets == 4
    assert bsi.quantum_safe_count == 4
    assert bsi.vulnerable_count == 0
    assert bsi.readiness_score == 100
    assert bsi.recommended_actions == []

    nist = analyze_cbom_dict(cbom, root=ROOT, profile="nist_ir_8547")
    assert nist.readiness_score == 100

    # Under CNSA 2.0, hybrids are transitional, while AES-256 and SHA-384 are compliant (2/4 = 50)
    cnsa = analyze_cbom_dict(cbom, root=ROOT, profile="nsa_cnsa_2_0")
    assert cnsa.readiness_score == 50


def test_pure_pqc_cnsa_2_0_compliant_vs_bsi_hybrid() -> None:
    cbom = _cyclonedx_cbom(
        [
            {
                "type": "cryptographic-asset",
                "name": "ML-KEM-1024",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "kem"},
                },
            },
            {
                "type": "cryptographic-asset",
                "name": "ML-DSA-87",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "signature"},
                },
            },
            {
                "type": "cryptographic-asset",
                "name": "LMS",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "signature"},
                },
            },
            {
                "type": "cryptographic-asset",
                "name": "AES-256",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "ae"},
                },
            },
            {
                "type": "cryptographic-asset",
                "name": "SHA-384",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "hash"},
                },
            },
        ]
    )

    cnsa = analyze_cbom_dict(cbom, root=ROOT, profile="nsa_cnsa_2_0")
    assert cnsa.readiness_score == 100
    assert cnsa.quantum_safe_count == 5
    assert all(f.compliant for f in cnsa.findings)

    # Under EU BSI hybrid, pure PQC assets (3/5) require classical pairing
    bsi = analyze_cbom_dict(cbom, root=ROOT, profile="eu_bsi_hybrid")
    assert bsi.readiness_score == 40
    assert len(bsi.recommended_actions) == 3


def test_empty_and_unknown_assets_and_file_loading(tmp_path: Path) -> None:
    empty_cbom = _cyclonedx_cbom([])
    empty_report = analyze_cbom_dict(empty_cbom, root=ROOT)
    assert empty_report.total_crypto_assets == 0
    assert empty_report.readiness_score == 0
    assert len(empty_report.recommended_actions) == 1

    mixed_cbom = _cyclonedx_cbom(
        [
            {
                "type": "cryptographic-asset",
                "name": "RSA",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {
                        "primitive": "pke",
                        "parameterSetIdentifier": "2048",
                    },
                },
            },
            {
                "type": "cryptographic-asset",
                "name": "Custom-Proprietary-Cipher-99",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "stream-cipher"},
                },
            },
        ]
    )

    cbom_file = tmp_path / "cbom.json"
    cbom_file.write_text(json.dumps(mixed_cbom), encoding="utf-8")

    file_report = analyze_cbom_file(cbom_file, root=ROOT, profile="nist_ir_8547")
    assert file_report.total_crypto_assets == 2
    assert file_report.findings[0].algorithm == "RSA-2048"
    assert file_report.findings[0].quantum_risk == "high"
    assert file_report.findings[1].algorithm == "Custom-Proprietary-Cipher-99"
    assert file_report.findings[1].quantum_risk == "unknown"
    assert file_report.findings[1].compliant is False
    assert file_report.readiness_score == 0

    bad_file = tmp_path / "bad.json"
    bad_file.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="Expected JSON object"):
        analyze_cbom_file(bad_file, root=ROOT)
