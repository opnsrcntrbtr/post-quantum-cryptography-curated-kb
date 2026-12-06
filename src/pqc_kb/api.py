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


_EXPLORER_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>PQC Curated Knowledge Base Explorer</title>
  <style>
    :root {
      --bg: #0b1020;
      --surface: #131a2e;
      --surface-alt: #1b2440;
      --border: #2a365c;
      --text: #e6ebf5;
      --muted: #98a6c8;
      --accent: #5ea1ff;
      --ok: #34d399;
      --warn: #fbbf24;
      --bad: #f87171;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    header {
      padding: 1.25rem 1.5rem;
      border-bottom: 1px solid var(--border);
      background: var(--surface);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 1rem;
    }
    header h1 { margin: 0; font-size: 1.25rem; }
    .subtitle { color: var(--muted); font-size: 0.875rem; }
    .health-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      font-size: 0.8rem;
    }
    .pill {
      padding: 0.25rem 0.6rem;
      border-radius: 999px;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      color: var(--text);
    }
    .pill.ok { border-color: var(--ok); color: var(--ok); }
    .pill.warn { border-color: var(--warn); color: var(--warn); }
    .pill.bad { border-color: var(--bad); color: var(--bad); }
    .tabs {
      max-width: 1200px;
      margin: 1rem auto 0 auto;
      padding: 0 1.25rem;
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
    }
    .tab-btn {
      background: var(--surface);
      color: var(--muted);
      border: 1px solid var(--border);
      border-radius: 0.375rem;
      padding: 0.55rem 1rem;
      font-size: 0.9rem;
      font-weight: 600;
      cursor: pointer;
    }
    .tab-btn:hover { color: var(--text); border-color: var(--accent); }
    .tab-btn.active {
      background: var(--accent);
      color: #071024;
      border-color: var(--accent);
    }
    main {
      max-width: 1200px;
      margin: 0 auto;
      padding: 1.25rem;
      display: grid;
      gap: 1.25rem;
    }
    .tab-panel { display: none; gap: 1.25rem; }
    .tab-panel.active { display: grid; }
    .controls {
      display: grid;
      grid-template-columns: 2fr 1fr 1fr auto auto;
      gap: 0.75rem;
      background: var(--surface);
      padding: 1rem;
      border: 1px solid var(--border);
      border-radius: 0.5rem;
      align-items: center;
    }
    .controls-inline {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      background: var(--surface);
      padding: 1rem;
      border: 1px solid var(--border);
      border-radius: 0.5rem;
      align-items: center;
    }
    .controls-inline input[type="search"],
    .controls-inline input[type="text"] {
      flex: 1 1 320px;
    }
    @media (max-width: 820px) {
      .controls { grid-template-columns: 1fr; }
    }
    input, select, button {
      padding: 0.55rem 0.75rem;
      border-radius: 0.375rem;
      border: 1px solid var(--border);
      background: var(--surface-alt);
      color: var(--text);
      font-size: 0.9rem;
    }
    button.primary {
      background: var(--accent);
      color: #071024;
      font-weight: 600;
      border: none;
      cursor: pointer;
    }
    button.primary:hover { opacity: 0.92; }
    .grid-two {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 1.25rem;
    }
    @media (max-width: 900px) {
      .grid-two { grid-template-columns: 1fr; }
    }
    section {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 0.5rem;
      padding: 1rem;
    }
    section h2 {
      margin: 0 0 0.75rem 0;
      font-size: 1rem;
      border-bottom: 1px solid var(--border);
      padding-bottom: 0.5rem;
    }
    .card {
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: 0.375rem;
      padding: 0.75rem;
      margin-bottom: 0.75rem;
    }
    .card.clickable { cursor: pointer; }
    .card.clickable:hover { border-color: var(--accent); }
    .meta {
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
      font-size: 0.75rem;
      color: var(--muted);
      margin-bottom: 0.4rem;
      align-items: center;
    }
    .badge {
      padding: 0.1rem 0.45rem;
      border-radius: 0.25rem;
      background: var(--bg);
      border: 1px solid var(--border);
      font-weight: 600;
    }
    .badge.tier-T1 { border-color: var(--ok); color: var(--ok); }
    .badge.tier-T4 { border-color: var(--accent); color: var(--accent); }
    .badge.tier-T3 { border-color: var(--muted); color: var(--text); }
    .badge.tier-T2 { border-color: var(--warn); color: var(--warn); }
    .badge.verified { border-color: var(--ok); color: var(--ok); }
    .badge.pending { border-color: var(--warn); color: var(--warn); }
    .badge.tag-jurisdiction { border-color: var(--accent); color: var(--accent); }
    .badge.tag-stance { border-color: var(--warn); color: var(--warn); }
    .badge.verdict-supported { border-color: var(--ok); color: var(--ok); }
    .badge.verdict-contradicted { border-color: var(--bad); color: var(--bad); }
    .badge.verdict-divergent { border-color: var(--warn); color: var(--warn); }
    .badge.verdict-insufficient_evidence { border-color: var(--muted); color: var(--muted); }
    blockquote {
      margin: 0.5rem 0 0 0;
      padding: 0.45rem 0.75rem;
      border-left: 3px solid var(--accent);
      background: rgba(94, 161, 255, 0.08);
      font-size: 0.85rem;
      color: var(--text);
    }
    .abstain-banner {
      padding: 0.75rem;
      border-radius: 0.375rem;
      border: 1px solid var(--warn);
      background: rgba(251, 191, 36, 0.1);
      color: var(--warn);
      font-size: 0.9rem;
      margin-bottom: 0.75rem;
    }
    .node-list {
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
      margin-bottom: 0.75rem;
    }
    .node-pill {
      padding: 0.25rem 0.6rem;
      border-radius: 999px;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      font-size: 0.8rem;
      cursor: pointer;
    }
    .node-pill:hover { border-color: var(--accent); color: var(--accent); }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.85rem;
    }
    th, td {
      text-align: left;
      padding: 0.5rem;
      border-bottom: 1px solid var(--border);
    }
    th { color: var(--muted); font-weight: 600; }
    pre.entry-body {
      white-space: pre-wrap;
      font-family: inherit;
      font-size: 0.875rem;
      color: var(--text);
      margin: 0.5rem 0 1rem 0;
    }
    a { color: var(--accent); text-decoration: none; }
    a:hover { text-decoration: underline; }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>PQC Curated Knowledge Base Explorer</h1>
      <div class="subtitle">
        Provenance-backed Post-Quantum Cryptography standards, algorithms, and migration
        intelligence
      </div>
    </div>
    <div id="health-bar" class="health-bar">
      <span class="pill">Loading KB status...</span>
    </div>
  </header>

  <nav class="tabs" role="tablist">
    <button class="tab-btn active" data-tab="search" onclick="switchTab('search')">
      Grounded Search
    </button>
    <button class="tab-btn" data-tab="verify" onclick="switchTab('verify')">
      Claim Verifier
    </button>
    <button class="tab-btn" data-tab="entries" onclick="switchTab('entries')">
      Entries &amp; Citations
    </button>
    <button class="tab-btn" data-tab="lineage" onclick="switchTab('lineage')">
      Lineage Graph
    </button>
    <button class="tab-btn" data-tab="cbom" onclick="switchTab('cbom')">
      CBOM Readiness
    </button>
    <button class="tab-btn" data-tab="ask" onclick="switchTab('ask')">
      Grounded Q&amp;A
    </button>
  </nav>

  <main>
    <div id="tab-search" class="tab-panel active">
      <form id="search-form" class="controls">
        <input
          id="search-input"
          type="search"
          placeholder="Search PQC claims & entries (e.g. ML-KEM-768, FIPS 204, CNSA 2.0)..."
        />
        <select id="domain-filter">
          <option value="">All Domains</option>
          <option value="standards">standards</option>
          <option value="algorithms">algorithms</option>
          <option value="implementations">implementations</option>
          <option value="vulnerabilities">vulnerabilities</option>
          <option value="compliance">compliance</option>
          <option value="migration">migration</option>
        </select>
        <select id="tier-filter">
          <option value="">All Tiers</option>
          <option value="T1">T1 (Standards / Regulators)</option>
          <option value="T4">T4 (Peer-Reviewed)</option>
          <option value="T3">T3 (OSS Libraries / Advisories)</option>
          <option value="T2">T2 (Preprints / Blogs)</option>
        </select>
        <label style="font-size: 0.85rem; display: flex; gap: 0.35rem; align-items: center;">
          <input id="superseded-toggle" type="checkbox" /> Include superseded
        </label>
        <button type="submit" class="primary">Search</button>
      </form>

      <section id="search-results-section">
        <h2>Grounded Search Results</h2>
        <div id="search-results" class="subtitle">
          Enter a query above to run tier-weighted grounded search with abstention.
        </div>
      </section>
    </div>

    <div id="tab-verify" class="tab-panel">
      <form id="verify-form" class="controls-inline">
        <input
          id="verify-input"
          type="search"
          placeholder="Enter a PQC claim to verify (e.g. FIPS 203 standardizes ML-KEM-768)..."
        />
        <button type="submit" class="primary">Verify Claim</button>
      </form>
      <section>
        <h2>Claim Verification Verdict</h2>
        <div id="verify-results" class="subtitle">
          Submit a claim to check supporting, contradicting, and jurisdictionally divergent
          evidence.
        </div>
      </section>
    </div>

    <div id="tab-entries" class="tab-panel">
      <div class="controls-inline">
        <select id="entries-domain-filter">
          <option value="">All Domains</option>
          <option value="standards">standards</option>
          <option value="algorithms">algorithms</option>
          <option value="implementations">implementations</option>
          <option value="vulnerabilities">vulnerabilities</option>
          <option value="compliance">compliance</option>
          <option value="migration">migration</option>
        </select>
        <select id="entries-tier-filter">
          <option value="">All Tiers</option>
          <option value="T1">T1 (Standards / Regulators)</option>
          <option value="T4">T4 (Peer-Reviewed)</option>
          <option value="T3">T3 (OSS Libraries / Advisories)</option>
          <option value="T2">T2 (Preprints / Blogs)</option>
        </select>
      </div>
      <div class="grid-two">
        <section>
          <h2>Curated KB Entries</h2>
          <div id="entries-list">Loading entries...</div>
        </section>
        <section>
          <h2>Entry &amp; Grounded Claims Inspector</h2>
          <div id="entry-detail" class="subtitle">
            Select an entry to inspect its full text, atomic claims, and quote verification status.
          </div>
        </section>
      </div>
    </div>

    <div id="tab-lineage" class="tab-panel">
      <form id="lineage-form" class="controls-inline">
        <input
          id="lineage-entity-input"
          type="search"
          placeholder="Trace entity (e.g. nist-fips-203-ml-kem) or blank for full graph..."
        />
        <label style="font-size:0.85rem; display:flex; align-items:center; gap:0.4rem;">
          Depth
          <input
            id="lineage-depth-input"
            type="number"
            min="0"
            max="10"
            value="3"
            style="width:72px;"
          />
        </label>
        <button type="submit" class="primary">Trace Lineage</button>
      </form>
      <section>
        <h2>Lineage &amp; Dependency Graph</h2>
        <div id="lineage-nodes" class="node-list"></div>
        <div style="overflow-x: auto;">
          <table>
            <thead>
              <tr>
                <th>Source</th>
                <th>Relation</th>
                <th>Target</th>
                <th>Entry ID</th>
                <th>As Of</th>
              </tr>
            </thead>
            <tbody id="graph-tbody">
              <tr><td colspan="5">Loading graph...</td></tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>

    <div id="tab-cbom" class="tab-panel">
      <div class="controls-inline">
        <select id="cbom-profile">
          <option value="nist_ir_8547">NIST IR 8547</option>
          <option value="nsa_cnsa_2_0">NSA CNSA 2.0</option>
          <option value="eu_bsi_hybrid">EU BSI / ANSSI Hybrid</option>
          <option value="in_rbi_readiness">India RBI / CERT-In Readiness</option>
        </select>
        <button type="button" id="cbom-sample-btn" onclick="loadSampleCBOM()">
          Load Sample CycloneDX 1.6 CBOM
        </button>
        <button type="button" class="primary" onclick="runCBOMAnalysis()">
          Analyze CBOM
        </button>
        <button type="button" id="cbom-roadmap-btn" onclick="runCBOMRoadmap()">
          Generate 2026-2035 Roadmap
        </button>
      </div>
      <section>
        <h2>CycloneDX 1.6+ CBOM JSON Input</h2>
        <textarea
          id="cbom-input"
          rows="10"
          style="width:100%; padding:0.75rem; border-radius:0.375rem;
                 border:1px solid var(--border); background:var(--surface-alt);
                 color:var(--text); font-family:monospace; font-size:0.85rem;"
          placeholder="Paste a CycloneDX 1.6+ CBOM JSON object or click Load Sample..."
        ></textarea>
      </section>
      <section>
        <h2>CBOM PQC Readiness Report</h2>
        <div id="cbom-results" class="subtitle">
          Load a sample or paste a CycloneDX 1.6+ CBOM JSON and click Analyze CBOM.
        </div>
      </section>
      <section>
        <h2>2026-2035 Migration Roadmap</h2>
        <div id="cbom-roadmap-results" class="subtitle">
          Click Generate 2026-2035 Roadmap to view phased migration milestones.
        </div>
      </section>
    </div>

    <div id="tab-ask" class="tab-panel">
      <form id="ask-form" class="controls-inline">
        <input
          id="ask-input"
          type="search"
          placeholder="Ask a PQC question (e.g. Does NSA CNSA 2.0 allow hybrid key exchange?)..."
        />
        <select id="ask-domain-filter">
          <option value="">All Domains</option>
          <option value="standards">standards</option>
          <option value="algorithms">algorithms</option>
          <option value="implementations">implementations</option>
          <option value="vulnerabilities">vulnerabilities</option>
          <option value="compliance">compliance</option>
          <option value="migration">migration</option>
        </select>
        <select id="ask-tier-filter">
          <option value="">All Tiers</option>
          <option value="T1">T1 (Standards / Regulators)</option>
          <option value="T4">T4 (Peer-Reviewed)</option>
          <option value="T3">T3 (OSS Libraries / Advisories)</option>
          <option value="T2">T2 (Preprints / Blogs)</option>
        </select>
        <button type="submit" class="primary">Ask</button>
      </form>
      <section>
        <h2>Grounded Answer &amp; Citations</h2>
        <div id="ask-results" class="subtitle">
          Ask a question above to get a citation-grounded answer or fail-closed abstention.
        </div>
      </section>
    </div>
  </main>

  <script>
    function escapeHtml(str) {
      return String(str ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
    }

    function switchTab(tabName) {
      document.querySelectorAll(".tab-btn").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.tab === tabName);
      });
      document.querySelectorAll(".tab-panel").forEach(panel => {
        panel.classList.toggle("active", panel.id === `tab-${tabName}`);
      });
    }

    function tierBadge(tier, score) {
      const t = escapeHtml(tier);
      const label = score !== undefined && score !== null ? `${t} (${escapeHtml(score)})` : t;
      return `<span class="badge tier-${t}">${label}</span>`;
    }

    function verificationBadge(verified) {
      return verified
        ? '<span class="badge verified">quote_verified: true</span>'
        : '<span class="badge pending">quote_verified: false (pending)</span>';
    }

    function jurisdictionAndStanceBadges(item) {
      const parts = [];
      if (item.jurisdiction) {
        const jur = escapeHtml(item.jurisdiction);
        parts.push(`<span class="badge tag-jurisdiction">jurisdiction: ${jur}</span>`);
      }
      if (item.stance) {
        parts.push(`<span class="badge tag-stance">stance: ${escapeHtml(item.stance)}</span>`);
      }
      return parts.join("");
    }

    async function loadHealth() {
      const bar = document.getElementById("health-bar");
      try {
        const res = await fetch("/api/health");
        const data = await res.json();
        const statusClass = data.valid ? "ok" : "warn";
        bar.innerHTML = [
          `<span class="pill ${statusClass}">valid: ${escapeHtml(data.valid)}</span>`,
          `<span class="pill">entries: ${escapeHtml(data.entries)}</span>`,
          `<span class="pill">claims: ${escapeHtml(data.claims)}</span>`,
          `<span class="pill">edges: ${escapeHtml(data.edges)}</span>`,
          `<span class="pill">sources: ${escapeHtml(data.sources)}</span>`
        ].join("");
      } catch (err) {
        bar.innerHTML = '<span class="pill warn">Failed to load /api/health</span>';
      }
    }

    async function loadEntries() {
      const domain = document.getElementById("entries-domain-filter").value;
      const tier = document.getElementById("entries-tier-filter").value;
      const params = new URLSearchParams();
      if (domain) params.set("domain", domain);
      if (tier) params.set("tier", tier);
      const url = "/api/entries" + (params.toString() ? `?${params.toString()}` : "");
      const container = document.getElementById("entries-list");
      try {
        const res = await fetch(url);
        const entries = await res.json();
        if (!entries.length) {
          container.innerHTML =
            '<div class="subtitle">No entries match the selected filters.</div>';
          return;
        }
        container.innerHTML = entries.map(item => {
          const fm = item.frontmatter;
          return `
            <div class="card clickable" onclick="openEntry('${escapeHtml(fm.id)}')">
              <div class="meta">
                ${tierBadge(fm.credibility_tier, fm.credibility_score)}
                <span class="badge">${escapeHtml(fm.domain)}</span>
                <span class="badge">${escapeHtml(fm.status)}</span>
                <span>as_of ${escapeHtml(fm.as_of)}</span>
              </div>
              <strong>${escapeHtml(fm.title)}</strong>
              <p style="margin:0.4rem 0 0 0; font-size:0.85rem; color:var(--muted);">
                ${escapeHtml(item.body_excerpt)}
              </p>
            </div>
          `;
        }).join("");
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error loading entries.</div>';
      }
    }

    function openEntry(entryId) {
      switchTab("entries");
      loadEntryDetail(entryId);
    }

    async function loadEntryDetail(entryId) {
      const container = document.getElementById("entry-detail");
      container.innerHTML = '<div class="subtitle">Loading entry...</div>';
      try {
        const res = await fetch(`/api/entries/${encodeURIComponent(entryId)}`);
        if (!res.ok) {
          container.innerHTML =
            `<div class="abstain-banner">Entry not found: ${escapeHtml(entryId)}</div>`;
          return;
        }
        const data = await res.json();
        const fm = data.frontmatter;
        const claimsHtml = data.claims.length
          ? data.claims.map(c => `
              <div class="card">
                <div class="meta">
                  <span class="badge">${escapeHtml(c.claim_id)}</span>
                  ${tierBadge(c.credibility_tier)}
                  ${verificationBadge(c.quote_verified)}
                  ${jurisdictionAndStanceBadges(c)}
                </div>
                <div>${escapeHtml(c.claim_text)}</div>
                <blockquote>${escapeHtml(c.quote_span)}</blockquote>
                <div class="meta" style="margin-top:0.4rem;">
                  <a href="${escapeHtml(c.source_url)}" target="_blank" rel="noopener noreferrer">
                    ${escapeHtml(c.source_url)}
                  </a>
                </div>
              </div>
            `).join("")
          : '<div class="subtitle">No atomic claims linked to this entry.</div>';

        container.innerHTML = `
          <div class="meta">
            <span class="badge">${escapeHtml(fm.id)}</span>
            ${tierBadge(fm.credibility_tier, fm.credibility_score)}
            <span class="badge">${escapeHtml(fm.domain)}</span>
            <span class="badge">${escapeHtml(fm.status)}</span>
          </div>
          <h3 style="margin:0.25rem 0 0.5rem 0;">${escapeHtml(fm.title)}</h3>
          <pre class="entry-body">${escapeHtml(data.body)}</pre>
          <h4 style="margin:0.75rem 0 0.5rem 0;">Atomic Claims (${data.claims.length})</h4>
          ${claimsHtml}
        `;
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error loading entry detail.</div>';
      }
    }

    async function runSearch(event) {
      if (event) event.preventDefault();
      const q = document.getElementById("search-input").value.trim();
      const container = document.getElementById("search-results");
      if (!q) {
        container.innerHTML =
          '<div class="subtitle">Enter a query above to run tier-weighted grounded search.</div>';
        return;
      }
      const params = new URLSearchParams({ q });
      const domain = document.getElementById("domain-filter").value;
      const tier = document.getElementById("tier-filter").value;
      const includeSuperseded = document.getElementById("superseded-toggle").checked;
      if (domain) params.set("domain", domain);
      if (tier) params.set("min_tier", tier);
      if (includeSuperseded) params.set("include_superseded", "true");

      try {
        const res = await fetch(`/api/search?${params.toString()}`);
        const data = await res.json();
        if (data.abstain) {
          const reason = escapeHtml(data.abstain_reason || "No grounded results met threshold.");
          container.innerHTML = `<div class="abstain-banner">Abstained: ${reason}</div>`;
          return;
        }
        const warningsHtml = (data.supersession_warnings || []).map(
          w => `<div class="abstain-banner">${escapeHtml(w)}</div>`
        ).join("");
        const resultsHtml = data.results.map(r => `
          <div class="card clickable" onclick="openEntry('${escapeHtml(r.entry_id)}')">
            <div class="meta">
              <span class="badge">${escapeHtml(r.kind)}</span>
              ${tierBadge(r.credibility_tier, r.credibility_score)}
              <span class="badge">${escapeHtml(r.domain)}</span>
              <span class="badge">${escapeHtml(r.status)}</span>
              <span class="badge">score: ${escapeHtml(r.score)}</span>
              ${verificationBadge(r.quote_verified)}
              ${jurisdictionAndStanceBadges(r)}
              <span>as_of ${escapeHtml(r.as_of)}</span>
            </div>
            <strong>${escapeHtml(r.title)}</strong>
            <div style="margin-top:0.35rem;">${escapeHtml(r.snippet)}</div>
            ${r.quote_span ? `<blockquote>${escapeHtml(r.quote_span)}</blockquote>` : ""}
            ${r.source_url ? `
              <div class="meta" style="margin-top:0.4rem;">
                <a href="${escapeHtml(r.source_url)}" target="_blank" rel="noopener noreferrer">
                  ${escapeHtml(r.source_url)}
                </a>
              </div>
            ` : ""}
          </div>
        `).join("");
        container.innerHTML = warningsHtml + resultsHtml;
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error running search.</div>';
      }
    }

    function renderClaimGroup(title, claims) {
      if (!claims || !claims.length) return "";
      const cards = claims.map(c => `
        <div class="card clickable" onclick="openEntry('${escapeHtml(c.entry_id)}')">
          <div class="meta">
            <span class="badge">${escapeHtml(c.claim_id)}</span>
            ${tierBadge(c.credibility_tier)}
            ${verificationBadge(c.quote_verified)}
            ${jurisdictionAndStanceBadges(c)}
            <span>as_of ${escapeHtml(c.as_of)}</span>
          </div>
          <div>${escapeHtml(c.claim_text)}</div>
          <blockquote>${escapeHtml(c.quote_span)}</blockquote>
          <div class="meta" style="margin-top:0.4rem;">
            <a href="${escapeHtml(c.source_url)}" target="_blank" rel="noopener noreferrer">
              ${escapeHtml(c.source_url)}
            </a>
          </div>
        </div>
      `).join("");
      return (
        `<h3 style="margin:0.9rem 0 0.5rem 0;">` +
        `${escapeHtml(title)} (${claims.length})</h3>${cards}`
      );
    }

    async function runVerify(event) {
      if (event) event.preventDefault();
      const claim = document.getElementById("verify-input").value.trim();
      const container = document.getElementById("verify-results");
      if (!claim) {
        container.innerHTML = '<div class="subtitle">Enter a claim above to verify it.</div>';
        return;
      }
      container.innerHTML = '<div class="subtitle">Verifying claim...</div>';
      try {
        const res = await fetch(`/api/verify?claim=${encodeURIComponent(claim)}`);
        const data = await res.json();
        const verdict = escapeHtml(data.verdict);
        container.innerHTML = `
          <div class="meta" style="margin-bottom:0.75rem;">
            <span class="badge verdict-${verdict}">verdict: ${verdict}</span>
            <span>${escapeHtml(data.summary)}</span>
          </div>
          ${renderClaimGroup("Supporting Claims", data.supporting_claims)}
          ${renderClaimGroup("Contradicting Claims", data.contradicting_claims)}
          ${renderClaimGroup("Divergent Claims", data.divergent_claims)}
        `;
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error verifying claim.</div>';
      }
    }

    function traceEntity(entityId) {
      document.getElementById("lineage-entity-input").value = entityId;
      loadLineage();
    }

    async function loadLineage(event) {
      if (event) event.preventDefault();
      const entity = document.getElementById("lineage-entity-input").value.trim();
      const depth = document.getElementById("lineage-depth-input").value || "3";
      const nodesDiv = document.getElementById("lineage-nodes");
      const tbody = document.getElementById("graph-tbody");
      try {
        const url = entity
          ? `/api/lineage/${encodeURIComponent(entity)}?depth=${encodeURIComponent(depth)}`
          : "/api/graph";
        const res = await fetch(url);
        const data = await res.json();
        if (data.nodes && data.nodes.length) {
          nodesDiv.innerHTML = data.nodes.map(n => `
            <span class="node-pill" onclick="traceEntity('${escapeHtml(n)}')">
              ${escapeHtml(n)}
            </span>
          `).join("");
        } else {
          nodesDiv.innerHTML = "";
        }
        const edges = data.edges || [];
        if (!edges.length) {
          tbody.innerHTML = '<tr><td colspan="5">No matching edges.</td></tr>';
          return;
        }
        tbody.innerHTML = edges.map(e => `
          <tr>
            <td>
              <a href="#" onclick="traceEntity('${escapeHtml(e.source)}'); return false;">
                ${escapeHtml(e.source)}
              </a>
            </td>
            <td><span class="badge">${escapeHtml(e.relation)}</span></td>
            <td>
              <a href="#" onclick="traceEntity('${escapeHtml(e.target)}'); return false;">
                ${escapeHtml(e.target)}
              </a>
            </td>
            <td>
              <a href="#" onclick="openEntry('${escapeHtml(e.entry_id)}'); return false;">
                ${escapeHtml(e.entry_id)}
              </a>
            </td>
            <td>${escapeHtml(e.as_of)}</td>
          </tr>
        `).join("");
      } catch (err) {
        tbody.innerHTML = '<tr><td colspan="5">Error loading lineage graph.</td></tr>';
      }
    }

    document.getElementById("search-form").addEventListener("submit", runSearch);
    document.getElementById("verify-form").addEventListener("submit", runVerify);
    document.getElementById("lineage-form").addEventListener("submit", loadLineage);
    document.getElementById("ask-form").addEventListener("submit", runAsk);
    document.getElementById("entries-domain-filter").addEventListener("change", loadEntries);
    document.getElementById("entries-tier-filter").addEventListener("change", loadEntries);

    async function runAsk(event) {
      if (event) event.preventDefault();
      const question = document.getElementById("ask-input").value.trim();
      const domain = document.getElementById("ask-domain-filter").value || null;
      const min_tier = document.getElementById("ask-tier-filter").value || null;
      const container = document.getElementById("ask-results");
      if (!question) {
        container.innerHTML =
          '<div class="subtitle">Enter a question above to run Grounded Q&amp;A.</div>';
        return;
      }
      container.innerHTML = '<div class="subtitle">Answering with grounded claims...</div>';
      try {
        const res = await fetch("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, domain, min_tier })
        });
        if (!res.ok) {
          container.innerHTML =
            `<div class="abstain-banner">Grounded Q&amp;A failed (HTTP ${res.status}).</div>`;
          return;
        }
        const data = await res.json();
        if (data.abstain) {
          const reason = escapeHtml(data.abstain_reason || "No grounded claims matched.");
          container.innerHTML = `<div class="abstain-banner">Abstained: ${reason}</div>`;
          return;
        }
        const divHtml = (data.divergences_noted || []).map(
          d => `<div class="abstain-banner">Divergence: ${escapeHtml(d)}</div>`
        ).join("");
        const citations = data.citations || [];
        const citLinks = citations.map(c => {
          const cid = escapeHtml(c.claim_id);
          const eid = escapeHtml(c.entry_id);
          return (
            `<a href="#" class="badge" onclick="openEntry('${eid}'); return false;">` +
            `[${cid}]</a>`
          );
        }).join(" ");
        const citCards = renderClaimGroup("Cited Grounded Claims", citations);
        container.innerHTML = `
          ${divHtml}
          <div class="card">
            <div class="meta">
              <span class="badge verified">mode: ${escapeHtml(data.mode)}</span>
              ${citLinks}
            </div>
            <div style="white-space:pre-wrap;">${escapeHtml(data.answer)}</div>
          </div>
          ${citCards}
        `;
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error running Grounded Q&amp;A.</div>';
      }
    }

    function loadSampleCBOM() {
      const sample = {
        bomFormat: "CycloneDX",
        specVersion: "1.6",
        version: 1,
        components: [
          {
            type: "cryptographic-asset",
            "bom-ref": "tls-server-cert",
            name: "RSA-2048",
            cryptoProperties: {
              assetType: "algorithm",
              algorithmProperties: { primitive: "pke", parameterSetIdentifier: "2048" }
            }
          },
          {
            type: "cryptographic-asset",
            "bom-ref": "tls-kex",
            name: "X25519MLKEM768",
            cryptoProperties: {
              assetType: "algorithm",
              algorithmProperties: { primitive: "kem" }
            }
          },
          {
            type: "cryptographic-asset",
            "bom-ref": "data-at-rest",
            name: "AES-256-GCM",
            cryptoProperties: {
              assetType: "algorithm",
              algorithmProperties: { primitive: "ae", parameterSetIdentifier: "256" }
            }
          }
        ]
      };
      document.getElementById("cbom-input").value = JSON.stringify(sample, null, 2);
    }

    async function runCBOMAnalysis() {
      const raw = document.getElementById("cbom-input").value.trim();
      const profile = document.getElementById("cbom-profile").value;
      const container = document.getElementById("cbom-results");
      if (!raw) {
        container.innerHTML =
          '<div class="abstain-banner">' +
          "Paste a CBOM JSON or click Load Sample CycloneDX 1.6 CBOM." +
          "</div>";
        return;
      }
      let cbomObj;
      try {
        cbomObj = JSON.parse(raw);
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Invalid JSON in CBOM input.</div>';
        return;
      }
      container.innerHTML = '<div class="subtitle">Analyzing CBOM...</div>';
      try {
        const res = await fetch("/api/cbom/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ cbom: cbomObj, profile })
        });
        if (!res.ok) {
          container.innerHTML =
            `<div class="abstain-banner">CBOM analysis failed (HTTP ${res.status}).</div>`;
          return;
        }
        const report = await res.json();
        const score = Number(report.readiness_score || 0);
        const scoreClass = score >= 80 ? "ok" : (score >= 50 ? "warn" : "bad");
        const actions = report.recommended_actions || [];
        const actionsList = actions.map(a => `<li>${escapeHtml(a)}</li>`).join("");
        const actionsHtml = actions.length
          ? `<ul style="margin:0.5rem 0 1rem 1.25rem; font-size:0.85rem;">${actionsList}</ul>`
          : "";
        const rowsHtml = (report.findings || []).map(f => {
          const kbLinks = (f.kb_entry_ids || []).map(id => {
            const safeId = escapeHtml(id);
            return `<a href="#" onclick="openEntry('${safeId}'); return false;">${safeId}</a>`;
          }).join(", ") || "—";
          const compBadge = f.compliant
            ? '<span class="badge verified">compliant</span>'
            : '<span class="badge verdict-contradicted">non-compliant</span>';
          return `
            <tr>
              <td>${escapeHtml(f.asset_name)}</td>
              <td><strong>${escapeHtml(f.algorithm)}</strong></td>
              <td><span class="badge">${escapeHtml(f.quantum_risk)}</span></td>
              <td>${compBadge}</td>
              <td>${escapeHtml(f.deadline || "—")}</td>
              <td>${escapeHtml(f.migration_target)}</td>
              <td>${kbLinks}</td>
            </tr>
          `;
        }).join("");
        container.innerHTML = `
          <div class="health-bar" style="margin-bottom:0.75rem;">
            <span class="pill ${scoreClass}">Readiness Score: ${escapeHtml(score)}/100</span>
            <span class="pill">profile: ${escapeHtml(report.profile)}</span>
            <span class="pill">assets: ${escapeHtml(report.total_crypto_assets)}</span>
            <span class="pill ok">quantum-safe: ${escapeHtml(report.quantum_safe_count)}</span>
            <span class="pill bad">vulnerable: ${escapeHtml(report.vulnerable_count)}</span>
          </div>
          ${actionsHtml}
          <div style="overflow-x:auto;">
            <table>
              <thead>
                <tr>
                  <th>Asset</th>
                  <th>Algorithm</th>
                  <th>Quantum Risk</th>
                  <th>Status</th>
                  <th>Deadline</th>
                  <th>Migration Target</th>
                  <th>KB Entries</th>
                </tr>
              </thead>
              <tbody>
                ${rowsHtml || '<tr><td colspan="7">No cryptographic assets found.</td></tr>'}
              </tbody>
            </table>
          </div>
        `;
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error analyzing CBOM.</div>';
      }
    }

    async function runCBOMRoadmap() {
      const raw = document.getElementById("cbom-input").value.trim();
      const profile = document.getElementById("cbom-profile").value;
      const container = document.getElementById("cbom-roadmap-results");
      if (!raw) {
        container.innerHTML =
          '<div class="abstain-banner">' +
          "Paste a CBOM JSON or click Load Sample CycloneDX 1.6 CBOM." +
          "</div>";
        return;
      }
      let cbomObj;
      try {
        cbomObj = JSON.parse(raw);
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Invalid JSON in CBOM input.</div>';
        return;
      }
      container.innerHTML = '<div class="subtitle">Generating 2026-2035 roadmap...</div>';
      try {
        const res = await fetch("/api/roadmap", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ cbom: cbomObj, profile })
        });
        if (!res.ok) {
          container.innerHTML =
            `<div class="abstain-banner">Roadmap generation failed (HTTP ${res.status}).</div>`;
          return;
        }
        const roadmap = await res.json();
        const phases = roadmap.phases || [];
        const cardsHtml = phases.map(phase => {
          const assetsHtml = (phase.assets || []).map(a =>
            `<span class="badge">${escapeHtml(a)}</span>`
          ).join(" ") || '<span class="subtitle">No assets in this phase</span>';
          const actionsHtml = (phase.actions || []).map(act =>
            `<li>${escapeHtml(act)}</li>`
          ).join("");
          const kbHtml = (phase.kb_entry_ids || []).map(id => {
            const safeId = escapeHtml(id);
            return `<a href="#" onclick="openEntry('${safeId}'); return false;">${safeId}</a>`;
          }).join(", ");
          const phaseClass = phase.phase === "immediate_2026_2027"
            ? "bad"
            : (phase.phase === "compliant" ? "ok" : "warn");
          const phaseHeaderStyle =
            "display:flex; justify-content:space-between; " +
            "align-items:center; gap:0.5rem; flex-wrap:wrap;";
          const actionsListHtml = actionsHtml
            ? `<ul style="margin:0.5rem 0 0.25rem 1.25rem; font-size:0.85rem;">${actionsHtml}</ul>`
            : "";
          const kbLineHtml = kbHtml
            ? `<div class="subtitle" style="margin-top:0.35rem;">KB References: ${kbHtml}</div>`
            : "";
          return `
            <div class="card" style="margin-bottom:0.75rem;">
              <div style="${phaseHeaderStyle}">
                <strong>${escapeHtml(phase.title)}</strong>
                <span class="pill ${phaseClass}">${escapeHtml(phase.deadline)}</span>
              </div>
              <div style="margin-top:0.5rem;">${assetsHtml}</div>
              ${actionsListHtml}
              ${kbLineHtml}
            </div>
          `;
        }).join("");
        const emptyPhases = '<div class="subtitle">No roadmap phases generated.</div>';
        container.innerHTML = `
          <div class="health-bar" style="margin-bottom:0.75rem;">
            <span class="pill">as_of: ${escapeHtml(roadmap.as_of)}</span>
            <span class="pill">profile: ${escapeHtml(roadmap.profile)}</span>
            <span class="pill">readiness: ${escapeHtml(roadmap.readiness_score)}/100</span>
            <span class="pill">assets: ${escapeHtml(roadmap.total_assets)}</span>
          </div>
          <div class="card-grid">${cardsHtml || emptyPhases}</div>
        `;
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error generating roadmap.</div>';
      }
    }

    loadHealth();
    loadEntries();
    loadLineage();
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def explorer_home() -> HTMLResponse:
    """Serve the single-page grounded PQC Knowledge Base Explorer."""
    return HTMLResponse(content=_EXPLORER_HTML)
