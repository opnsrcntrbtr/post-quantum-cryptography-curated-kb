"""MCP server exposing PQC-KB retrieval, verification, lineage, and guarded triggers."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import cast, get_args

from mcp.server.mcpserver import MCPServer

from pqc_kb.cbom import ComplianceProfile, analyze_cbom_dict, generate_migration_roadmap
from pqc_kb.ralph.audit import run_audit
from pqc_kb.retrieval.engine import RetrievalEngine, sync_from_github_release
from pqc_kb.retrieval.qa import answer_grounded_question
from pqc_kb.scan import scan_repo_to_cbom
from pqc_kb.schemas import CredibilityTier, EntryDomain, OnDemandRunConfig
from pqc_kb.verify.manifest import verify_kb_manifest
from pqc_kb.watch.runner import run_watch

mcp = MCPServer("pqc-kb")

_VALID_DOMAINS: tuple[str, ...] = get_args(EntryDomain)
_VALID_TIERS: tuple[str, ...] = get_args(CredibilityTier)
_VALID_PROFILES: tuple[str, ...] = get_args(ComplianceProfile)


def _resolve_root() -> Path:
    """Resolve the repository root from `PQC_KB_ROOT` or the current working directory."""
    env_root = os.environ.get("PQC_KB_ROOT")
    if env_root:
        return Path(env_root)
    return Path.cwd()


def _parse_domain(domain: str | None) -> EntryDomain | None:
    """Validate and narrow an optional domain string to `EntryDomain`."""
    if domain is None:
        return None
    if domain not in _VALID_DOMAINS:
        raise ValueError(f"Invalid domain '{domain}'. Expected one of: {', '.join(_VALID_DOMAINS)}")
    return cast(EntryDomain, domain)


def _parse_tier(min_tier: str | None) -> CredibilityTier | None:
    """Validate and narrow an optional tier string to `CredibilityTier`."""
    if min_tier is None:
        return None
    if min_tier not in _VALID_TIERS:
        raise ValueError(
            f"Invalid min_tier '{min_tier}'. Expected one of: {', '.join(_VALID_TIERS)}"
        )
    return cast(CredibilityTier, min_tier)


def _parse_profile(profile: str) -> ComplianceProfile:
    """Validate and narrow a compliance profile string to `ComplianceProfile`."""
    if profile not in _VALID_PROFILES:
        raise ValueError(
            f"Invalid profile '{profile}'. Expected one of: {', '.join(_VALID_PROFILES)}"
        )
    return cast(ComplianceProfile, profile)


@mcp.tool()
def search_pqc_kb(
    query: str,
    domain: str | None = None,
    min_tier: str | None = None,
    include_superseded: bool = False,
    limit: int = 10,
) -> dict[str, object]:
    """Search curated PQC KB entries and claims with optional domain/tier filters."""
    engine = RetrievalEngine(_resolve_root())
    response = engine.search(
        query,
        domain=_parse_domain(domain),
        min_tier=_parse_tier(min_tier),
        include_superseded=include_superseded,
        limit=limit,
    )
    return response.model_dump()


@mcp.tool()
def get_entry(entry_id: str) -> dict[str, object]:
    """Fetch a curated KB entry's frontmatter, body, claims, and graph edges by ID."""
    engine = RetrievalEngine(_resolve_root())
    entry = engine.get_entry(entry_id)
    if entry is None:
        return {"error": f"Entry not found: {entry_id}", "entry_id": entry_id}
    return entry


@mcp.tool()
def verify_claim(claim_text: str) -> dict[str, object]:
    """Verify a PQC claim against active grounded claims in the knowledge base."""
    engine = RetrievalEngine(_resolve_root())
    return engine.verify_claim(claim_text).model_dump()


@mcp.tool()
def trace_lineage(entity_id: str, max_depth: int = 3) -> dict[str, object]:
    """Trace lineage and dependency edges for a PQC entity up to `max_depth`."""
    engine = RetrievalEngine(_resolve_root())
    return engine.trace_lineage(entity_id, max_depth=max_depth).model_dump()


@mcp.tool()
def sync_kb(
    dest_dir: str = ".cache/index",
    repo: str = "opnsrcntrbtr/post-quantum-cryptography-curated-kb",
) -> dict[str, object]:
    """Download the latest prebuilt SQLite FTS5 index from GitHub Releases."""
    raw_dest = Path(dest_dir)
    dest_path = raw_dest if raw_dest.is_absolute() else _resolve_root() / raw_dest
    return sync_from_github_release(dest_path, repo=repo).model_dump()


@mcp.tool()
def trigger_watch(
    source_id: str | None = None,
    url: str | None = None,
    domain: str | None = None,
    max_items: int = 5,
    dry_run: bool = True,
) -> dict[str, object]:
    """Trigger a guarded watch run (enforces 1 <= max_items <= 10, publish=False)."""
    if not (1 <= max_items <= 10):
        raise ValueError("max_items must be between 1 and 10")
    config = OnDemandRunConfig(
        mode="watch",
        source_id=source_id,
        url=url,
        domain=_parse_domain(domain),
        max_items=max_items,
        publish=False,
        dry_run=dry_run,
    )
    return run_watch(_resolve_root(), config).model_dump()


@mcp.tool()
def trigger_audit(
    entry_id: str | None = None,
    domain: str | None = None,
    dry_run: bool = True,
) -> dict[str, object]:
    """Trigger a guarded audit run (never sets publish=True)."""
    config = OnDemandRunConfig(
        mode="audit",
        entry_id=entry_id,
        domain=_parse_domain(domain),
        publish=False,
        dry_run=dry_run,
    )
    return run_audit(_resolve_root(), config).model_dump()


@mcp.tool()
def analyze_cbom(
    cbom_json: str,
    profile: str = "nist_ir_8547",
) -> dict[str, object]:
    """Analyze a CycloneDX 1.6+ CBOM JSON string for PQC readiness."""
    parsed_profile = _parse_profile(profile)
    loaded: object = json.loads(cbom_json)
    if not isinstance(loaded, dict):
        raise ValueError("cbom_json must decode to a JSON object")
    payload: dict[str, object] = {str(k): v for k, v in loaded.items()}  # pyright: ignore[reportUnknownVariableType,reportUnknownArgumentType]
    return analyze_cbom_dict(
        payload,
        root=_resolve_root(),
        profile=parsed_profile,
    ).model_dump()


@mcp.tool()
def verify_kb_integrity() -> dict[str, object]:
    """Verify KB, config, and source registry files against `kb/manifest.json`."""
    return verify_kb_manifest(_resolve_root()).model_dump()


@mcp.tool()
def scan_repo_crypto(
    path: str,
    profile: str = "nist_ir_8547",
) -> dict[str, object]:
    """Scan a repository directory into a CycloneDX 1.6 CBOM and analyze PQC readiness."""
    parsed_profile = _parse_profile(profile)
    raw_path = Path(path)
    target = raw_path if raw_path.is_absolute() else _resolve_root() / raw_path
    cbom = scan_repo_to_cbom(target)
    report = analyze_cbom_dict(
        cbom,
        root=_resolve_root(),
        profile=parsed_profile,
    )
    return {
        "cbom": cbom,
        "report": report.model_dump(),
    }


@mcp.tool()
def ask_pqc_kb(
    question: str,
    domain: str | None = None,
    min_tier: str | None = None,
) -> dict[str, object]:
    """Answer a PQC question grounded in verified KB claims with citations or abstention."""
    return answer_grounded_question(
        question,
        root=_resolve_root(),
        domain=_parse_domain(domain),
        min_tier=_parse_tier(min_tier),
    ).model_dump()


@mcp.tool()
def generate_migration_roadmap_tool(
    cbom_json: str,
    profile: str = "nist_ir_8547",
) -> dict[str, object]:
    """Generate a phased 2026-2035 PQC migration roadmap from a CycloneDX 1.6+ CBOM JSON string."""
    parsed_profile = _parse_profile(profile)
    loaded: object = json.loads(cbom_json)
    if not isinstance(loaded, dict):
        raise ValueError("cbom_json must decode to a JSON object")
    payload: dict[str, object] = {str(k): v for k, v in loaded.items()}  # pyright: ignore[reportUnknownVariableType,reportUnknownArgumentType]
    report = analyze_cbom_dict(
        payload,
        root=_resolve_root(),
        profile=parsed_profile,
    )
    return generate_migration_roadmap(report).model_dump()


def main() -> None:
    """Run the PQC-KB MCP server over stdio."""
    mcp.run()
