"""Lightweight FastAPI web API and tabbed Explorer for the PQC Knowledge Base.

Designed for Vercel Python serverless deployment: imports only FastAPI, stdlib,
`pqc_kb.loader`, `pqc_kb.schemas`, and `pqc_kb.retrieval` (zero heavy ML/vector
dependencies).
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from pqc_kb.cbom import (
    CBOMAnalysisReport,
    ComplianceProfile,
    MigrationRoadmap,
    analyze_cbom_dict,
    generate_migration_roadmap,
)
from pqc_kb.explorer_ui import EXPLORER_HTML
from pqc_kb.loader import (
    ParsedEntry,
    load_claims,
    load_entries,
    load_graph,
    validate_repo,
)
from pqc_kb.retrieval import (
    ClaimVerificationResponse,
    LineageResponse,
    RetrievalEngine,
    SearchResponse,
)
from pqc_kb.retrieval.qa import GroundedAnswer, answer_grounded_question
from pqc_kb.schemas import (
    AtomicClaim,
    CredibilityTier,
    EntryDomain,
    EntryStatus,
    GraphDocument,
    GraphEdge,
)
from pqc_kb.verify.manifest import KBManifest, build_kb_manifest, verify_kb_manifest

app = FastAPI(title="PQC Curated Knowledge Base API", version="0.2.0")


def get_repo_root() -> Path:
    """Resolve the repository root cleanly for local and Vercel environments."""
    env_root = os.environ.get("PQC_KB_ROOT")
    if env_root:
        return Path(env_root)
    candidate = Path(__file__).resolve().parents[2]
    if (candidate / "kb").exists():
        return candidate
    return Path.cwd()


def _get_engine() -> RetrievalEngine:
    return RetrievalEngine(get_repo_root())


def _load_all_entries(root: Path) -> list[ParsedEntry]:
    return load_entries(root / "kb" / "entries")


def _load_all_claims(root: Path) -> list[AtomicClaim]:
    claims_path = root / "kb" / "claims.jsonl"
    if not claims_path.exists():
        return []
    return load_claims(claims_path)


def _load_graph_doc(root: Path) -> GraphDocument:
    graph_path = root / "kb" / "graph.json"
    if not graph_path.exists():
        return GraphDocument(as_of="", edges=[])
    return load_graph(graph_path)


def _make_excerpt(body: str, max_chars: int = 280) -> str:
    lines = [
        line.strip()
        for line in body.splitlines()
        if line.strip() and not line.startswith("#")
    ]
    collapsed = " ".join(lines)
    if len(collapsed) <= max_chars:
        return collapsed
    return collapsed[: max_chars - 3].rstrip() + "..."


@app.get("/api/health")
def health() -> dict[str, object]:
    """Return repository health and validation counts."""
    root = get_repo_root()
    report = validate_repo(root)
    return {
        "status": "ok",
        "valid": report.ok,
        "entries": report.entries_count,
        "claims": report.claims_count,
        "edges": report.edges_count,
        "sources": report.sources_count,
    }


@app.get("/api/entries")
def list_entries(
    domain: EntryDomain | None = None,
    tier: CredibilityTier | None = None,
    status: EntryStatus | None = None,
) -> list[dict[str, object]]:
    """List curated KB entries with optional domain, tier, and status filters."""
    root = get_repo_root()
    entries = _load_all_entries(root)
    results: list[dict[str, object]] = []
    for entry in entries:
        fm = entry.frontmatter
        if domain is not None and fm.domain != domain:
            continue
        if tier is not None and fm.credibility_tier != tier:
            continue
        if status is not None and fm.status != status:
            continue
        results.append(
            {
                "frontmatter": fm.model_dump(),
                "body_excerpt": _make_excerpt(entry.body),
            }
        )
    return results


@app.get("/api/entries/{entry_id}")
def get_entry(entry_id: str) -> dict[str, object]:
    """Return full entry details, linked claims, and linked lineage graph edges."""
    detail = _get_engine().get_entry(entry_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Entry '{entry_id}' not found")
    return detail


@app.get("/api/claims")
def list_claims(
    entry_id: str | None = None,
    tier: CredibilityTier | None = None,
    verified_only: bool = False,
) -> list[dict[str, object]]:
    """List atomic claims with optional entry_id, tier, and verification filters."""
    root = get_repo_root()
    claims = _load_all_claims(root)
    filtered: list[dict[str, object]] = []
    for claim in claims:
        if entry_id is not None and claim.entry_id != entry_id:
            continue
        if tier is not None and claim.credibility_tier != tier:
            continue
        if verified_only and not claim.quote_verified:
            continue
        filtered.append(claim.model_dump())
    return filtered


@app.get("/api/graph")
def get_graph(entity: str | None = None) -> dict[str, object]:
    """Return lineage graph edges, optionally filtered by source or target entity."""
    root = get_repo_root()
    graph = _load_graph_doc(root)
    edges: list[GraphEdge] = graph.edges
    if entity is not None and entity.strip():
        needle = entity.strip().lower()
        edges = [
            e
            for e in edges
            if needle in e.source.lower() or needle in e.target.lower()
        ]
    return {
        "as_of": graph.as_of,
        "edges": [e.model_dump() for e in edges],
    }


@app.get("/api/search", response_model=SearchResponse)
def search_kb(
    q: str,
    domain: EntryDomain | None = None,
    min_tier: CredibilityTier | None = None,
    include_superseded: bool = False,
    limit: int = Query(default=10, ge=1, le=100),
) -> SearchResponse:
    """Delegate grounded search across entries and atomic claims to RetrievalEngine."""
    return _get_engine().search(
        q,
        domain=domain,
        min_tier=min_tier,
        include_superseded=include_superseded,
        limit=limit,
    )


@app.get("/api/verify", response_model=ClaimVerificationResponse)
def verify_claim_endpoint(
    claim: str = Query(..., min_length=1),
) -> ClaimVerificationResponse:
    """Verify a natural-language PQC claim against active KB atomic claims."""
    return _get_engine().verify_claim(claim)


@app.get("/api/lineage/{entity_id}", response_model=LineageResponse)
def trace_lineage_endpoint(
    entity_id: str,
    depth: int = Query(default=3, ge=0, le=10),
) -> LineageResponse:
    """Trace BFS lineage subgraph for an entity up to `depth` hops."""
    return _get_engine().trace_lineage(entity_id, max_depth=depth)


class CBOMAnalyzeRequest(BaseModel):
    """Request payload for CycloneDX 1.6+ CBOM PQC readiness analysis."""

    cbom: dict[str, object]
    profile: ComplianceProfile = "nist_ir_8547"


class AskRequest(BaseModel):
    """Request payload for grounded PQC question answering."""

    question: str
    domain: EntryDomain | None = None
    min_tier: CredibilityTier | None = None


@app.post("/api/ask", response_model=GroundedAnswer)
def ask_endpoint(request: AskRequest) -> GroundedAnswer:
    """Answer a PQC question grounded in verified KB claims with fail-closed abstention."""
    if not request.question.strip():
        raise HTTPException(status_code=422, detail="Question must not be empty")
    return answer_grounded_question(
        request.question,
        root=get_repo_root(),
        domain=request.domain,
        min_tier=request.min_tier,
    )


@app.post("/api/cbom/analyze", response_model=CBOMAnalysisReport)
def analyze_cbom_endpoint(request: CBOMAnalyzeRequest) -> CBOMAnalysisReport:
    """Analyze a CycloneDX 1.6+ CBOM JSON payload against a PQC compliance profile."""
    return analyze_cbom_dict(
        request.cbom,
        root=get_repo_root(),
        profile=request.profile,
    )


@app.post("/api/roadmap", response_model=MigrationRoadmap)
def roadmap_endpoint(request: CBOMAnalyzeRequest) -> MigrationRoadmap:
    """Generate a phased 2026-2035 PQC migration roadmap from a CycloneDX CBOM payload."""
    report = analyze_cbom_dict(
        request.cbom,
        root=get_repo_root(),
        profile=request.profile,
    )
    return generate_migration_roadmap(report)


@app.get("/api/manifest")
def get_manifest() -> dict[str, object]:
    """Return the KB cryptographic manifest and its verification status."""
    root = get_repo_root()
    manifest_path = root / "kb" / "manifest.json"
    verification = verify_kb_manifest(root)

    manifest: KBManifest
    if manifest_path.is_file():
        try:
            manifest = KBManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            manifest = build_kb_manifest(root)
    else:
        manifest = build_kb_manifest(root)

    return {
        "manifest": manifest.model_dump(),
        "verification": verification.model_dump(),
    }


@app.get("/", response_class=HTMLResponse)
def explorer_home() -> HTMLResponse:
    """Serve the single-page grounded PQC Knowledge Base Explorer."""
    return HTMLResponse(content=EXPLORER_HTML)
