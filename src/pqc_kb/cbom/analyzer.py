"""CycloneDX 1.6+ CBOM parser and PQC readiness analyzer."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal, cast

import yaml
from pydantic import BaseModel, Field

ComplianceProfile = Literal[
    "nist_ir_8547",
    "nsa_cnsa_2_0",
    "eu_bsi_hybrid",
    "in_rbi_readiness",
]
QuantumRisk = Literal["critical", "high", "medium", "quantum_safe", "unknown"]
NistStatus = Literal[
    "deprecated_2030_disallowed_2035",
    "approved_pqc",
    "approved_hybrid",
    "approved_symmetric_hash",
    "legacy_weak",
]
CnsaStatus = Literal["non_compliant", "compliant", "transitional"]
BsiStatus = Literal[
    "non_compliant",
    "compliant_hybrid",
    "pure_pqc_needs_hybrid",
    "approved_symmetric_hash",
]


class AlgorithmRule(BaseModel):
    """Single algorithm compliance rule loaded from `config/cbom_rules.yaml`."""

    quantum_risk: Literal["critical", "high", "medium", "quantum_safe"]
    nist_ir_8547: NistStatus
    cnsa_2_0: CnsaStatus
    bsi_hybrid: BsiStatus
    migration_target: str
    kb_entry_ids: list[str] = Field(default_factory=list)


class CBOMRulesConfig(BaseModel):
    """Versioned CBOM rules configuration."""

    as_of: str
    source: str
    algorithms: dict[str, AlgorithmRule]


class CBOMFinding(BaseModel):
    """Assessment finding for a single cryptographic asset in a CBOM."""

    asset_name: str
    algorithm: str
    quantum_risk: QuantumRisk
    compliant: bool
    deadline: str | None = None
    migration_target: str
    kb_entry_ids: list[str] = Field(default_factory=list)
    notes: str = ""


class CBOMAnalysisReport(BaseModel):
    """Full PQC readiness report for a CycloneDX CBOM."""

    as_of: str
    bom_format: str
    spec_version: str
    profile: ComplianceProfile
    total_crypto_assets: int
    quantum_safe_count: int
    vulnerable_count: int
    readiness_score: int = Field(ge=0, le=100)
    findings: list[CBOMFinding]
    recommended_actions: list[str]


def load_cbom_rules(root: Path) -> CBOMRulesConfig:
    """Load and validate `config/cbom_rules.yaml` relative to `root`."""
    rules_path = root / "config" / "cbom_rules.yaml"
    raw: object = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
    return CBOMRulesConfig.model_validate(raw)


def _as_str(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _as_dict(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        return {}
    return {str(k): v for k, v in value.items()}  # pyright: ignore[reportUnknownVariableType,reportUnknownArgumentType]


def _compact_key(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", text).upper()


def _normalize_algorithm(
    raw_name: str,
    primitive: str,
    param_set: str,
    curve: str,
    algorithms: dict[str, AlgorithmRule],
) -> str:
    """Normalize CycloneDX component name / algorithmProperties to a canonical rule key."""
    upper_map = {key.upper(): key for key in algorithms}
    compact_map = {_compact_key(key): key for key in algorithms}

    candidates: list[str] = []
    if raw_name:
        candidates.append(raw_name)
        normalized = re.sub(r"[\s_]+", "-", raw_name)
        candidates.append(normalized)

        # Strip common cipher-suite / block-mode / parameter suffixes
        for suffix_re in (
            r"-(GCM|CBC|CTR|CCM|ECB|CFB|OFB|XTS)$",
            r"-SHA2-\d+[sf]$",
            r"-SHAKE-\d+[sf]$",
        ):
            stripped = re.sub(suffix_re, "", normalized, flags=re.IGNORECASE)
            if stripped != normalized:
                candidates.append(stripped)

    # Combine base name + parameterSetIdentifier / curve when CycloneDX splits them
    base = raw_name or primitive
    for qualifier in (param_set, curve):
        if base and qualifier:
            clean_qual = qualifier.replace("-", "") if "P-" in qualifier.upper() else qualifier
            candidates.append(f"{base}-{clean_qual}")
            candidates.append(f"{base}-{qualifier}")

    for cand in candidates:
        upper_cand = cand.upper()
        if upper_cand in upper_map:
            return upper_map[upper_cand]
        compact_cand = _compact_key(cand)
        if compact_cand in compact_map:
            return compact_map[compact_cand]

    # Prefix family fallbacks (e.g. SLH-DSA-*, LMS-*, XMSS-*, ML-KEM-768+X25519)
    upper_raw = raw_name.upper()
    if "X25519" in upper_raw and "MLKEM768" in _compact_key(raw_name):
        if "SHA256" in upper_raw and "mlkem768x25519-sha256" in algorithms:
            return "mlkem768x25519-sha256"
        if "X25519MLKEM768" in algorithms:
            return "X25519MLKEM768"
    for family in ("SLH-DSA", "LMS", "XMSS"):
        if upper_raw.startswith(family) and family in algorithms:
            return family

    return raw_name or primitive or "unknown"


def _evaluate_rule(
    asset_name: str,
    algorithm: str,
    rule: AlgorithmRule,
    profile: ComplianceProfile,
) -> CBOMFinding:
    """Evaluate a matched algorithm rule under the selected compliance profile."""
    kb_ids = list(rule.kb_entry_ids)
    deadline: str | None = None
    notes = ""

    if profile == "nist_ir_8547":
        compliant = rule.nist_ir_8547 in {
            "approved_pqc",
            "approved_hybrid",
            "approved_symmetric_hash",
        }
        if rule.nist_ir_8547 == "deprecated_2030_disallowed_2035":
            deadline = "2030 (deprecated) / 2035 (disallowed)"
            notes = "Quantum-vulnerable under NIST IR 8547; plan migration before 2030."
        elif rule.nist_ir_8547 == "legacy_weak":
            deadline = "Immediate (legacy weak)"
            notes = "Legacy weak primitive disallowed by NIST IR 8547."
        else:
            notes = f"NIST IR 8547 status: {rule.nist_ir_8547}."

    elif profile == "nsa_cnsa_2_0":
        compliant = rule.cnsa_2_0 == "compliant"
        if rule.cnsa_2_0 == "transitional":
            deadline = "2030-2033 (CNSA 2.0 transition)"
            notes = "Transitional only; CNSA 2.0 targets Category 5 / 256-bit equivalents."
        elif rule.cnsa_2_0 == "non_compliant":
            deadline = "2025-2030 (non-compliant)"
            notes = "Non-compliant with NSA CNSA 2.0."
        else:
            notes = "Compliant with NSA CNSA 2.0."

    elif profile == "eu_bsi_hybrid":
        compliant = rule.bsi_hybrid in {"compliant_hybrid", "approved_symmetric_hash"}
        if rule.bsi_hybrid == "pure_pqc_needs_hybrid":
            deadline = "Immediate (hybrid required)"
            notes = "BSI TR-02102 / ANSSI requires pairing pure PQC with a classical algorithm."
        elif rule.bsi_hybrid == "non_compliant":
            deadline = "Immediate (quantum-vulnerable)"
            notes = "Non-compliant under EU BSI / ANSSI hybrid policy."
        else:
            notes = f"EU BSI / ANSSI status: {rule.bsi_hybrid}."

    else:  # in_rbi_readiness
        compliant = rule.nist_ir_8547 in {
            "approved_pqc",
            "approved_hybrid",
            "approved_symmetric_hash",
        }
        if "rbi-cert-in-pqc-readiness" not in kb_ids:
            kb_ids.append("rbi-cert-in-pqc-readiness")
        if rule.nist_ir_8547 == "deprecated_2030_disallowed_2035":
            deadline = "2030 (RBI / CERT-In readiness milestone)"
            notes = "Quantum-vulnerable; prioritize crypto-agility and PQC migration."
        elif rule.nist_ir_8547 == "legacy_weak":
            deadline = "Immediate (legacy weak)"
            notes = "Legacy weak primitive; remediate immediately."
        else:
            notes = "Aligned with RBI / CERT-In PQC readiness guidance."

    return CBOMFinding(
        asset_name=asset_name,
        algorithm=algorithm,
        quantum_risk=rule.quantum_risk,
        compliant=compliant,
        deadline=deadline,
        migration_target=rule.migration_target,
        kb_entry_ids=kb_ids,
        notes=notes,
    )


def analyze_cbom_dict(
    payload: dict[str, object],
    *,
    root: Path,
    profile: ComplianceProfile = "nist_ir_8547",
) -> CBOMAnalysisReport:
    """Analyze an in-memory CycloneDX 1.6+ CBOM dictionary against `config/cbom_rules.yaml`."""
    rules_cfg = load_cbom_rules(root)
    bom_format = _as_str(payload.get("bomFormat")) or "CycloneDX"
    spec_version = _as_str(payload.get("specVersion")) or "unknown"

    raw_components = payload.get("components")
    components: list[object] = (
        cast("list[object]", raw_components) if isinstance(raw_components, list) else []
    )

    findings: list[CBOMFinding] = []
    for item in components:
        comp = _as_dict(item)
        if not comp:
            continue

        comp_type = _as_str(comp.get("type"))
        has_crypto_props = isinstance(comp.get("cryptoProperties"), dict)
        if comp_type != "cryptographic-asset" and not has_crypto_props:
            continue

        asset_name = _as_str(comp.get("name")) or _as_str(comp.get("bom-ref")) or "unknown-asset"
        crypto_props = _as_dict(comp.get("cryptoProperties"))
        alg_props = _as_dict(crypto_props.get("algorithmProperties"))

        canonical_alg = _normalize_algorithm(
            raw_name=_as_str(comp.get("name")),
            primitive=_as_str(alg_props.get("primitive")),
            param_set=_as_str(alg_props.get("parameterSetIdentifier")),
            curve=_as_str(alg_props.get("curve")),
            algorithms=rules_cfg.algorithms,
        )

        rule = rules_cfg.algorithms.get(canonical_alg)
        if rule is None:
            findings.append(
                CBOMFinding(
                    asset_name=asset_name,
                    algorithm=canonical_alg,
                    quantum_risk="unknown",
                    compliant=False,
                    deadline=None,
                    migration_target="Review against NIST IR 8547 / PQC standards",
                    kb_entry_ids=["nist-ir-8547-transition"],
                    notes="Algorithm not present in cbom_rules.yaml; manual review required.",
                )
            )
        else:
            findings.append(_evaluate_rule(asset_name, canonical_alg, rule, profile))

    total = len(findings)
    quantum_safe_count = sum(1 for f in findings if f.quantum_risk == "quantum_safe")
    vulnerable_count = sum(1 for f in findings if f.quantum_risk in {"critical", "high", "medium"})
    compliant_count = sum(1 for f in findings if f.compliant)

    readiness_score = 0 if total == 0 else max(0, min(100, round(100 * compliant_count / total)))

    actions: list[str] = []
    seen_actions: set[str] = set()
    if total == 0:
        actions.append(
            "No cryptographic assets found in CBOM; "
            "verify CycloneDX cryptoProperties instrumentation."
        )
    else:
        for finding in findings:
            if finding.compliant:
                continue
            action = (
                f"Migrate {finding.asset_name} ({finding.algorithm}) -> {finding.migration_target}"
            )
            if action not in seen_actions:
                seen_actions.add(action)
                actions.append(action)

    return CBOMAnalysisReport(
        as_of=rules_cfg.as_of,
        bom_format=bom_format,
        spec_version=spec_version,
        profile=profile,
        total_crypto_assets=total,
        quantum_safe_count=quantum_safe_count,
        vulnerable_count=vulnerable_count,
        readiness_score=readiness_score,
        findings=findings,
        recommended_actions=actions,
    )


def analyze_cbom_file(
    cbom_path: Path,
    *,
    root: Path,
    profile: ComplianceProfile = "nist_ir_8547",
) -> CBOMAnalysisReport:
    """Load a CycloneDX 1.6+ CBOM JSON file and analyze it."""
    loaded: object = json.loads(cbom_path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        msg = f"Expected JSON object at root of CBOM file: {cbom_path}"
        raise ValueError(msg)
    payload: dict[str, object] = {str(k): v for k, v in loaded.items()}  # pyright: ignore[reportUnknownVariableType,reportUnknownArgumentType]
    return analyze_cbom_dict(payload, root=root, profile=profile)
