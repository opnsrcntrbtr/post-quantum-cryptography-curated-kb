"""Phased 2026-2035 PQC migration roadmap generator from CBOM analysis reports."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from pqc_kb.cbom.analyzer import CBOMAnalysisReport, CBOMFinding, ComplianceProfile

PhaseId = Literal[
    "immediate_2026_2027",
    "near_term_2028_2030",
    "long_term_2031_2035",
    "compliant",
]


class RoadmapPhase(BaseModel):
    """Single milestone phase in a PQC migration roadmap."""

    phase: PhaseId
    title: str
    deadline: str
    assets: list[str] = Field(default_factory=list)
    actions: list[str] = Field(default_factory=list)
    kb_entry_ids: list[str] = Field(default_factory=list)


class MigrationRoadmap(BaseModel):
    """Phased 2026-2035 PQC migration roadmap tailored to a compliance profile."""

    as_of: str
    profile: ComplianceProfile
    readiness_score: int = Field(ge=0, le=100)
    total_assets: int = Field(ge=0)
    phases: list[RoadmapPhase]
    markdown: str


_PROFILE_LABELS: dict[ComplianceProfile, str] = {
    "nist_ir_8547": "NIST IR 8547 (2030 Deprecated / 2035 Disallowed)",
    "nsa_cnsa_2_0": "NSA CNSA 2.0 (Category 5 / 256-bit Target)",
    "eu_bsi_hybrid": "EU BSI TR-02102 / ANSSI (Mandatory Hybrid PQC)",
    "in_rbi_readiness": "RBI / CERT-In PQC Readiness",
}

_PHASE_METADATA: dict[PhaseId, tuple[str, str]] = {
    "immediate_2026_2027": (
        "Immediate Remediation & Crypto-Agility (2026-2027)",
        "2026-2027",
    ),
    "near_term_2028_2030": (
        "Near-Term Quantum-Vulnerable Migration (2028-2030)",
        "2028-2030",
    ),
    "long_term_2031_2035": (
        "Long-Term Symmetric & Full Disallowance Transition (2031-2035)",
        "2031-2035",
    ),
    "compliant": (
        "Compliant & Quantum-Safe Baseline",
        "Ongoing maintenance",
    ),
}


def _classify_phase(finding: CBOMFinding, profile: ComplianceProfile) -> PhaseId:
    """Assign a finding to a 2026-2035 migration phase based on profile and risk."""
    if finding.compliant:
        return "compliant"

    if finding.quantum_risk in {"critical", "unknown"}:
        return "immediate_2026_2027"

    if finding.deadline and "immediate" in finding.deadline.lower():
        return "immediate_2026_2027"

    if profile == "nsa_cnsa_2_0":
        if finding.quantum_risk == "high":
            return "immediate_2026_2027"
        if finding.quantum_risk == "medium":
            return "near_term_2028_2030"
        return "long_term_2031_2035"

    if profile == "eu_bsi_hybrid":
        if finding.quantum_risk in {"high", "quantum_safe"}:
            return "immediate_2026_2027"
        return "near_term_2028_2030"

    # nist_ir_8547 and in_rbi_readiness
    if finding.quantum_risk == "high":
        return "near_term_2028_2030"
    return "long_term_2031_2035"


def _library_upgrade_hint(finding: CBOMFinding, profile: ComplianceProfile) -> str:
    """Return concrete library/protocol upgrade guidance for a non-compliant finding."""
    alg_upper = finding.algorithm.upper()
    target_upper = finding.migration_target.upper()

    if any(tok in alg_upper or tok in target_upper for tok in ("X25519", "ECDH", "KEM", "TLS")):
        if profile == "nsa_cnsa_2_0":
            return (
                "Upgrade TLS/KEM stack to OpenSSL 3.5+ or Go 1.24+ "
                "(enable ML-KEM-1024 for CNSA 2.0; use X25519MLKEM768 for transitional hybrid)."
            )
        return (
            "Upgrade TLS/KEM stack to OpenSSL 3.5+ or Go 1.24+ "
            "with X25519MLKEM768 hybrid key exchange."
        )

    if any(tok in alg_upper or tok in target_upper for tok in ("RSA", "ECDSA", "ED25519", "DSA")):
        return (
            "Adopt ML-DSA-65 / ML-DSA-87 via OpenSSL 3.5+ (or liboqs) "
            "and stage hybrid X.509 certificate chains."
        )

    return (
        "Adopt crypto-agility abstractions (OpenSSL 3.5+ / Go 1.24+) "
        "and standardize on Category 5 / 256-bit primitives where required."
    )


def _format_action(finding: CBOMFinding, profile: ComplianceProfile) -> str:
    """Format a concrete, deduplicable action item for a finding."""
    if finding.compliant:
        return f"Maintain {finding.asset_name} ({finding.algorithm}) under {profile}."
    hint = _library_upgrade_hint(finding, profile)
    return (
        f"Migrate {finding.asset_name} ({finding.algorithm}) -> "
        f"{finding.migration_target}. {hint}"
    )


def _render_markdown(
    report: CBOMAnalysisReport,
    phases: list[RoadmapPhase],
) -> str:
    """Render a human-readable Markdown PQC migration roadmap."""
    profile_label = _PROFILE_LABELS[report.profile]
    lines: list[str] = [
        f"# PQC Migration Roadmap — {profile_label}",
        "",
        f"- **As of:** `{report.as_of}`",
        f"- **Profile:** `{report.profile}`",
        f"- **Readiness Score:** `{report.readiness_score}/100`",
        f"- **Total Cryptographic Assets:** `{report.total_crypto_assets}`",
        "",
        "## Recommended Platform & Library Targets",
        "",
        "- **TLS / Key Exchange:** `X25519MLKEM768` hybrid key exchange (OpenSSL 3.5+ / Go 1.24+).",
        (
            "- **Crypto Libraries:** `OpenSSL 3.5+` (native ML-KEM / ML-DSA) "
            "and `Go 1.24+` (`crypto/mlkem`)."
        ),
        "",
    ]

    for phase in phases:
        lines.append(f"## {phase.title}")
        lines.append("")
        lines.append(f"- **Target Window:** {phase.deadline}")
        if phase.assets:
            lines.append(f"- **Assets ({len(phase.assets)}):** {', '.join(phase.assets)}")
        else:
            lines.append("- **Assets (0):** None")

        if phase.actions:
            lines.append("- **Actions:**")
            for action in phase.actions:
                lines.append(f"  - {action}")

        if phase.kb_entry_ids:
            lines.append(f"- **KB References:** {', '.join(phase.kb_entry_ids)}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def generate_migration_roadmap(report: CBOMAnalysisReport) -> MigrationRoadmap:
    """Group CBOM findings into phased 2026-2035 milestones tailored to `report.profile`."""
    phase_order: tuple[PhaseId, ...] = (
        "immediate_2026_2027",
        "near_term_2028_2030",
        "long_term_2031_2035",
        "compliant",
    )
    assets_by_phase: dict[PhaseId, list[str]] = {pid: [] for pid in phase_order}
    actions_by_phase: dict[PhaseId, list[str]] = {pid: [] for pid in phase_order}
    kb_by_phase: dict[PhaseId, list[str]] = {pid: [] for pid in phase_order}

    for finding in report.findings:
        pid = _classify_phase(finding, report.profile)
        asset_label = f"{finding.asset_name} ({finding.algorithm})"
        if asset_label not in assets_by_phase[pid]:
            assets_by_phase[pid].append(asset_label)

        action = _format_action(finding, report.profile)
        if action not in actions_by_phase[pid]:
            actions_by_phase[pid].append(action)

        for kb_id in finding.kb_entry_ids:
            if kb_id not in kb_by_phase[pid]:
                kb_by_phase[pid].append(kb_id)

    phases: list[RoadmapPhase] = []
    for pid in phase_order:
        title, deadline = _PHASE_METADATA[pid]
        phases.append(
            RoadmapPhase(
                phase=pid,
                title=title,
                deadline=deadline,
                assets=assets_by_phase[pid],
                actions=actions_by_phase[pid],
                kb_entry_ids=kb_by_phase[pid],
            )
        )

    markdown = _render_markdown(report, phases)
    return MigrationRoadmap(
        as_of=report.as_of,
        profile=report.profile,
        readiness_score=report.readiness_score,
        total_assets=report.total_crypto_assets,
        phases=phases,
        markdown=markdown,
    )
