"""SARIF 2.1.0 exporter and CI gate evaluation for CycloneDX CBOM analysis reports."""

from __future__ import annotations

from typing import Literal, cast

from pqc_kb.cbom.analyzer import CBOMAnalysisReport, CBOMFinding, QuantumRisk

FailOnLevel = Literal["none", "critical", "high", "medium"]

SARIF_SCHEMA_URI = (
    "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/main/"
    "sarif-2.1/schema/sarif-schema-2.1.0.json"
)
_TOOL_INFO_URI = "https://github.com/ianpinto/post-quantum-cryptography-curated-kb"
_KB_BASE_URI = "https://pqc-kb.vercel.app/kb"

_RISK_TO_LEVEL: dict[QuantumRisk, Literal["error", "warning", "note"]] = {
    "critical": "error",
    "high": "error",
    "medium": "warning",
    "unknown": "warning",
    "quantum_safe": "warning",
}

_FAIL_THRESHOLDS: dict[FailOnLevel, frozenset[QuantumRisk]] = {
    "none": frozenset(),
    "critical": frozenset({"critical"}),
    "high": frozenset({"critical", "high"}),
    "medium": frozenset({"critical", "high", "medium"}),
}


def should_fail_gate(report: CBOMAnalysisReport, fail_on: FailOnLevel) -> bool:
    """Return True if any non-compliant finding meets or exceeds the `fail_on` severity."""
    threshold = _FAIL_THRESHOLDS[fail_on]
    if not threshold:
        return False
    return any((not f.compliant) and f.quantum_risk in threshold for f in report.findings)


def _extract_occurrences_by_asset(
    cbom: dict[str, object],
) -> dict[str, list[dict[str, object]]]:
    """Index CBOM component `evidence.occurrences` by component name and bom-ref."""
    raw_components = cbom.get("components")
    if not isinstance(raw_components, list):
        return {}

    index: dict[str, list[dict[str, object]]] = {}
    for item in cast("list[object]", raw_components):
        if not isinstance(item, dict):
            continue
        comp = cast("dict[str, object]", item)
        evidence = comp.get("evidence")
        if not isinstance(evidence, dict):
            continue
        raw_occ = cast("dict[str, object]", evidence).get("occurrences")
        if not isinstance(raw_occ, list):
            continue

        occ_list: list[dict[str, object]] = []
        for occ in cast("list[object]", raw_occ):
            if isinstance(occ, dict):
                occ_list.append(cast("dict[str, object]", occ))
        if not occ_list:
            continue

        for key_field in ("name", "bom-ref"):
            key_val = comp.get(key_field)
            if isinstance(key_val, str) and key_val.strip():
                existing = index.setdefault(key_val.strip(), [])
                existing.extend(occ_list)
    return index


def _build_locations(
    finding: CBOMFinding,
    occ_index: dict[str, list[dict[str, object]]],
) -> list[dict[str, object]]:
    """Build SARIF `locations` entries from CBOM occurrences or logical asset fallback."""
    occurrences = occ_index.get(finding.asset_name) or occ_index.get(finding.algorithm) or []
    locations: list[dict[str, object]] = []
    seen: set[tuple[str, int | None]] = set()

    for occ in occurrences:
        raw_uri = occ.get("location")
        if not isinstance(raw_uri, str) or not raw_uri.strip():
            continue
        uri = raw_uri.strip()
        raw_line = occ.get("line")
        line = raw_line if isinstance(raw_line, int) and not isinstance(raw_line, bool) else None
        key = (uri, line)
        if key in seen:
            continue
        seen.add(key)

        physical: dict[str, object] = {
            "artifactLocation": {"uri": uri},
        }
        if line is not None and line >= 1:
            physical["region"] = {"startLine": line}
        locations.append({"physicalLocation": physical})

    if not locations:
        locations.append(
            {
                "logicalLocations": [
                    {
                        "name": finding.asset_name,
                        "kind": "cryptographic-asset",
                    }
                ]
            }
        )
    return locations


def _build_rule(finding: CBOMFinding, rule_id: str, profile: str) -> dict[str, object]:
    """Create a SARIF `reportingDescriptor` rule entry for a finding's algorithm."""
    help_uri = (
        f"{_KB_BASE_URI}/{finding.kb_entry_ids[0]}"
        if finding.kb_entry_ids
        else _TOOL_INFO_URI
    )
    return {
        "id": rule_id,
        "name": finding.algorithm,
        "shortDescription": {
            "text": f"Post-quantum cryptography compliance check for {finding.algorithm}"
        },
        "fullDescription": {
            "text": (
                f"{finding.notes or 'Cryptographic asset requires post-quantum review.'} "
                f"Migration target: {finding.migration_target}."
            )
        },
        "helpUri": help_uri,
        "properties": {
            "tags": ["security", "cryptography", "post-quantum", profile],
            "kb_entry_ids": list(finding.kb_entry_ids),
        },
    }


def cbom_report_to_sarif(
    report: CBOMAnalysisReport,
    cbom: dict[str, object],
    *,
    tool_version: str = "0.2.0",
) -> dict[str, object]:
    """Convert a `CBOMAnalysisReport` and source CBOM dict into a SARIF 2.1.0 document."""
    occ_index = _extract_occurrences_by_asset(cbom)
    rules_by_id: dict[str, dict[str, object]] = {}
    results: list[dict[str, object]] = []

    for finding in report.findings:
        if finding.compliant:
            continue

        rule_id = f"pqc/{finding.algorithm}"
        if rule_id not in rules_by_id:
            rules_by_id[rule_id] = _build_rule(finding, rule_id, report.profile)

        level = _RISK_TO_LEVEL[finding.quantum_risk]
        message_parts = [
            f"{finding.asset_name} uses {finding.algorithm} ({finding.quantum_risk} quantum risk)."
        ]
        if finding.notes:
            message_parts.append(finding.notes)
        message_parts.append(f"Migrate to: {finding.migration_target}.")

        results.append(
            {
                "ruleId": rule_id,
                "level": level,
                "message": {"text": " ".join(message_parts)},
                "locations": _build_locations(finding, occ_index),
                "properties": {
                    "algorithm": finding.algorithm,
                    "quantum_risk": finding.quantum_risk,
                    "profile": report.profile,
                    "deadline": finding.deadline,
                    "kb_entry_ids": list(finding.kb_entry_ids),
                },
            }
        )

    return {
        "$schema": SARIF_SCHEMA_URI,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "pqc-kb",
                        "version": tool_version,
                        "informationUri": _TOOL_INFO_URI,
                        "rules": list(rules_by_id.values()),
                    }
                },
                "results": results,
            }
        ],
    }
