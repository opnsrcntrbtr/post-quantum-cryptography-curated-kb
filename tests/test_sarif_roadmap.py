"""Offline unit tests for SARIF 2.1.0 export, CI gate evaluation, and PQC migration roadmaps."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import yaml

from pqc_kb.cbom import (
    CBOMAnalysisReport,
    CBOMFinding,
    ComplianceProfile,
    analyze_cbom_dict,
    generate_migration_roadmap,
)
from pqc_kb.scan import cbom_report_to_sarif, should_fail_gate

REPO_ROOT = Path(__file__).resolve().parent.parent


def _sample_cbom() -> dict[str, object]:
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "components": [
            {
                "type": "cryptographic-asset",
                "bom-ref": "crypto-rsa-1024",
                "name": "RSA-1024",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "pke"},
                },
                "evidence": {
                    "occurrences": [
                        {"location": "src/legacy_auth.py", "line": 42},
                        {"location": "src/legacy_auth.py", "line": 99},
                    ]
                },
            },
            {
                "type": "cryptographic-asset",
                "bom-ref": "crypto-x25519",
                "name": "X25519",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "key-agreement"},
                },
                "evidence": {
                    "occurrences": [{"location": "nginx/tls.conf", "line": 12}],
                },
            },
            {
                "type": "cryptographic-asset",
                "bom-ref": "crypto-ml-kem-768",
                "name": "ML-KEM-768",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": "kem"},
                },
                "evidence": {
                    "occurrences": [{"location": "src/pqc_tls.py", "line": 7}],
                },
            },
        ],
    }


def test_cbom_report_to_sarif_structure_and_locations() -> None:
    cbom = _sample_cbom()
    report = analyze_cbom_dict(cbom, root=REPO_ROOT, profile="nist_ir_8547")
    sarif = cbom_report_to_sarif(report, cbom, tool_version="0.2.0")

    assert sarif["version"] == "2.1.0"
    assert isinstance(sarif["$schema"], str)
    assert "sarif-schema-2.1.0" in sarif["$schema"]

    runs = cast("list[dict[str, object]]", sarif["runs"])
    assert len(runs) == 1
    run = runs[0]

    tool = cast("dict[str, object]", run["tool"])
    driver = cast("dict[str, object]", tool["driver"])
    assert driver["name"] == "pqc-kb"
    assert driver["version"] == "0.2.0"

    rules = cast("list[dict[str, object]]", driver["rules"])
    rule_ids = {cast("str", r["id"]) for r in rules}
    assert rule_ids == {"pqc/RSA-1024", "pqc/X25519"}
    for rule in rules:
        help_uri = cast("str", rule["helpUri"])
        assert help_uri.startswith("https://")

    results = cast("list[dict[str, object]]", run["results"])
    assert len(results) == 2

    by_rule = {cast("str", res["ruleId"]): res for res in results}
    assert by_rule["pqc/RSA-1024"]["level"] == "error"
    assert by_rule["pqc/X25519"]["level"] == "error"

    rsa_locs = cast("list[dict[str, object]]", by_rule["pqc/RSA-1024"]["locations"])
    assert len(rsa_locs) == 2
    first_phys = cast("dict[str, object]", rsa_locs[0]["physicalLocation"])
    first_art = cast("dict[str, object]", first_phys["artifactLocation"])
    first_reg = cast("dict[str, object]", first_phys["region"])
    assert first_art["uri"] == "src/legacy_auth.py"
    assert first_reg["startLine"] == 42


def test_cbom_report_to_sarif_logical_location_fallback() -> None:
    report = CBOMAnalysisReport(
        as_of="2026-12-06",
        bom_format="CycloneDX",
        spec_version="1.6",
        profile="nist_ir_8547",
        total_crypto_assets=1,
        quantum_safe_count=0,
        vulnerable_count=1,
        readiness_score=0,
        findings=[
            CBOMFinding(
                asset_name="api.example.com:443",
                algorithm="X25519",
                quantum_risk="high",
                compliant=False,
                deadline="2030 (deprecated)",
                migration_target="X25519MLKEM768",
                kb_entry_ids=["ietf-rfc-10024-tls-mlkem"],
                notes="Classical TLS key exchange.",
            )
        ],
        recommended_actions=[],
    )
    sarif = cbom_report_to_sarif(report, {"bomFormat": "CycloneDX", "components": []})
    runs = cast("list[dict[str, object]]", sarif["runs"])
    results = cast("list[dict[str, object]]", runs[0]["results"])
    assert len(results) == 1
    locs = cast("list[dict[str, object]]", results[0]["locations"])
    logical = cast("list[dict[str, object]]", locs[0]["logicalLocations"])
    assert logical[0]["name"] == "api.example.com:443"


def test_should_fail_gate_thresholds() -> None:
    def _report_with_risk(
        risk: str,
        *,
        compliant: bool = False,
    ) -> CBOMAnalysisReport:
        finding = CBOMFinding(
            asset_name="asset",
            algorithm="ALG",
            quantum_risk=risk,  # type: ignore[arg-type]
            compliant=compliant,
            migration_target="ML-KEM-768",
        )
        return CBOMAnalysisReport(
            as_of="2026-12-06",
            bom_format="CycloneDX",
            spec_version="1.6",
            profile="nist_ir_8547",
            total_crypto_assets=1,
            quantum_safe_count=1 if risk == "quantum_safe" else 0,
            vulnerable_count=0 if risk == "quantum_safe" else 1,
            readiness_score=100 if compliant else 0,
            findings=[finding],
            recommended_actions=[],
        )

    crit = _report_with_risk("critical")
    high = _report_with_risk("high")
    med = _report_with_risk("medium")
    safe = _report_with_risk("quantum_safe", compliant=True)

    assert should_fail_gate(crit, "none") is False
    assert should_fail_gate(crit, "critical") is True
    assert should_fail_gate(crit, "high") is True
    assert should_fail_gate(crit, "medium") is True

    assert should_fail_gate(high, "critical") is False
    assert should_fail_gate(high, "high") is True
    assert should_fail_gate(high, "medium") is True

    assert should_fail_gate(med, "critical") is False
    assert should_fail_gate(med, "high") is False
    assert should_fail_gate(med, "medium") is True

    assert should_fail_gate(safe, "medium") is False


def test_generate_migration_roadmap_across_profiles() -> None:
    cbom = _sample_cbom()
    profiles: tuple[ComplianceProfile, ...] = (
        "nist_ir_8547",
        "nsa_cnsa_2_0",
        "eu_bsi_hybrid",
        "in_rbi_readiness",
    )

    for profile in profiles:
        report = analyze_cbom_dict(cbom, root=REPO_ROOT, profile=profile)
        roadmap = generate_migration_roadmap(report)

        assert roadmap.profile == profile
        assert roadmap.total_assets == 3
        assert roadmap.readiness_score == report.readiness_score
        assert len(roadmap.phases) == 4
        assert [p.phase for p in roadmap.phases] == [
            "immediate_2026_2027",
            "near_term_2028_2030",
            "long_term_2031_2035",
            "compliant",
        ]

        # Concrete library upgrade targets must appear in rendered markdown.
        assert "OpenSSL 3.5+" in roadmap.markdown
        assert "Go 1.24+" in roadmap.markdown
        assert "X25519MLKEM768" in roadmap.markdown

        by_phase = {p.phase: p for p in roadmap.phases}
        assert "RSA-1024 (RSA-1024)" in by_phase["immediate_2026_2027"].assets

        if profile in {"nist_ir_8547", "in_rbi_readiness"}:
            assert "X25519 (X25519)" in by_phase["near_term_2028_2030"].assets
            assert "ML-KEM-768 (ML-KEM-768)" in by_phase["compliant"].assets
        elif profile == "eu_bsi_hybrid":
            # Pure ML-KEM-768 requires hybrid under EU BSI TR-02102 / ANSSI.
            assert "ML-KEM-768 (ML-KEM-768)" in by_phase["immediate_2026_2027"].assets
        else:  # nsa_cnsa_2_0
            assert "X25519 (X25519)" in by_phase["immediate_2026_2027"].assets


def test_github_workflow_template_is_valid_yaml() -> None:
    wf_path = REPO_ROOT / ".github" / "workflows" / "pqc-scan-template.yml"
    loaded = cast("dict[str, object]", yaml.safe_load(wf_path.read_text(encoding="utf-8")))
    # PyYAML parses `on:` as boolean True in YAML 1.1.
    triggers = loaded.get("on") if "on" in loaded else loaded.get(True)  # type: ignore[call-overload]
    assert isinstance(triggers, dict)
    assert "workflow_call" in triggers
    assert "workflow_dispatch" in triggers
    wf_text = wf_path.read_text(encoding="utf-8")
    assert "github/codeql-action/upload-sarif@v3" in wf_text
    assert "--sarif-out" in wf_text
    assert "--fail-on" in wf_text
