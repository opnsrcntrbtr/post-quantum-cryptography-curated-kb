"""Lightweight FastAPI web API and single-page Explorer for the PQC Knowledge Base.

Designed for Vercel Python serverless deployment: imports only FastAPI, stdlib,
`pqc_kb.loader`, and `pqc_kb.schemas` (no heavy ML/vector dependencies).
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from pqc_kb.loader import (
    ParsedEntry,
    load_claims,
    load_entries,
    load_graph,
    load_retrieval_config,
    validate_repo,
)
from pqc_kb.schemas import (
    AtomicClaim,
    CredibilityTier,
    EntryDomain,
    EntryStatus,
    GraphDocument,
    GraphEdge,
    RetrievalConfig,
)

app = FastAPI(title="PQC Curated Knowledge Base API", version="0.1.0")

_TIER_RANK: dict[CredibilityTier, int] = {
    "T1": 4,
    "T4": 3,
    "T3": 2,
    "T2": 1,
}

_DEFAULT_TIER_WEIGHTS: dict[CredibilityTier, float] = {
    "T1": 1.3,
    "T2": 1.0,
    "T3": 1.15,
    "T4": 1.2,
}

_DEFAULT_ABSTAIN_THRESHOLD = 0.35


class SearchResultItem(BaseModel):
    """Single ranked search hit from `/api/search`."""

    kind: Literal["claim", "entry"]
    id: str
    entry_id: str
    title: str
    domain: EntryDomain
    status: EntryStatus
    text: str
    quote_span: str | None = None
    quote_verified: bool = False
    source_url: str
    credibility_tier: CredibilityTier
    as_of: str
    score: float


class SearchResponse(BaseModel):
    """Response payload for `/api/search`."""

    query: str
    abstain: bool
    threshold: float
    total: int
    results: list[SearchResultItem]


def get_repo_root() -> Path:
    """Resolve the repository root cleanly for local and Vercel environments."""
    env_root = os.environ.get("PQC_KB_ROOT")
    if env_root:
        return Path(env_root)
    candidate = Path(__file__).resolve().parents[2]
    if (candidate / "kb").exists():
        return candidate
    return Path.cwd()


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


def _load_retrieval_settings(root: Path) -> tuple[dict[CredibilityTier, float], float]:
    config_path = root / "config" / "retrieval.yaml"
    if config_path.exists():
        cfg: RetrievalConfig = load_retrieval_config(config_path)
        return cfg.tier_weights, cfg.abstain_threshold
    return _DEFAULT_TIER_WEIGHTS, _DEFAULT_ABSTAIN_THRESHOLD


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


def _tokenize_query(query: str) -> list[str]:
    raw_tokens = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", query.lower())
    expanded: list[str] = []
    seen: set[str] = set()
    for tok in raw_tokens:
        if tok not in seen:
            expanded.append(tok)
            seen.add(tok)
        if "-" in tok:
            for part in tok.split("-"):
                if part and part not in seen:
                    expanded.append(part)
                    seen.add(part)
    return expanded


def _score_text(
    *,
    query: str,
    tokens: list[str],
    searchable_text: str,
    priority_text: str,
    tier_weight: float,
) -> float:
    if not tokens:
        return 0.0
    haystack = searchable_text.lower()
    priority = priority_text.lower()

    matched = sum(1 for tok in tokens if tok in haystack)
    if matched == 0:
        return 0.0

    coverage = matched / len(tokens)
    priority_hits = sum(1 for tok in tokens if tok in priority)
    priority_bonus = 0.15 * (priority_hits / len(tokens))
    phrase_bonus = 0.2 if query.strip().lower() in haystack else 0.0

    raw_score = (coverage + priority_bonus + phrase_bonus) * tier_weight
    return round(raw_score, 4)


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
    root = get_repo_root()
    entries = _load_all_entries(root)
    matched_entry = next((e for e in entries if e.frontmatter.id == entry_id), None)
    if matched_entry is None:
        raise HTTPException(status_code=404, detail=f"Entry '{entry_id}' not found")

    claims = [c.model_dump() for c in _load_all_claims(root) if c.entry_id == entry_id]
    graph = _load_graph_doc(root)
    edges = [
        e.model_dump()
        for e in graph.edges
        if e.entry_id == entry_id or e.source == entry_id or e.target == entry_id
    ]
    return {
        "frontmatter": matched_entry.frontmatter.model_dump(),
        "body": matched_entry.body,
        "claims": claims,
        "edges": edges,
    }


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
    """Deterministic lexical + tier-weighted search across entries and atomic claims."""
    root = get_repo_root()
    tier_weights, threshold = _load_retrieval_settings(root)
    tokens = _tokenize_query(q)
    if not tokens:
        return SearchResponse(
            query=q,
            abstain=True,
            threshold=threshold,
            total=0,
            results=[],
        )

    entries = _load_all_entries(root)
    entries_by_id: dict[str, ParsedEntry] = {e.frontmatter.id: e for e in entries}
    claims = _load_all_claims(root)

    claims_by_entry: dict[str, list[AtomicClaim]] = {}
    for claim in claims:
        claims_by_entry.setdefault(claim.entry_id, []).append(claim)

    min_rank = _TIER_RANK[min_tier] if min_tier is not None else 0
    candidates: list[SearchResultItem] = []

    for claim in claims:
        parent = entries_by_id.get(claim.entry_id)
        if parent is None:
            continue
        if not include_superseded and (
            claim.status in ("superseded", "retracted")
            or parent.frontmatter.status in ("superseded", "retracted")
        ):
            continue
        if domain is not None and parent.frontmatter.domain != domain:
            continue
        if _TIER_RANK[claim.credibility_tier] < min_rank:
            continue

        searchable = " ".join(
            [
                claim.subject_entity,
                claim.predicate,
                claim.claim_text,
                claim.quote_span,
                parent.frontmatter.title,
                " ".join(parent.frontmatter.tags),
            ]
        )
        priority = f"{claim.subject_entity} {parent.frontmatter.title}"
        score = _score_text(
            query=q,
            tokens=tokens,
            searchable_text=searchable,
            priority_text=priority,
            tier_weight=tier_weights.get(claim.credibility_tier, 1.0),
        )
        if score >= threshold:
            candidates.append(
                SearchResultItem(
                    kind="claim",
                    id=claim.claim_id,
                    entry_id=claim.entry_id,
                    title=parent.frontmatter.title,
                    domain=parent.frontmatter.domain,
                    status=claim.status,
                    text=claim.claim_text,
                    quote_span=claim.quote_span,
                    quote_verified=claim.quote_verified,
                    source_url=claim.source_url,
                    credibility_tier=claim.credibility_tier,
                    as_of=claim.as_of,
                    score=score,
                )
            )

    for entry in entries:
        fm = entry.frontmatter
        if not include_superseded and fm.status in ("superseded", "retracted"):
            continue
        if domain is not None and fm.domain != domain:
            continue
        if _TIER_RANK[fm.credibility_tier] < min_rank:
            continue

        searchable = " ".join(
            [
                fm.id,
                fm.title,
                " ".join(fm.tags),
                entry.body,
            ]
        )
        priority = f"{fm.title} {' '.join(fm.tags)}"
        score = _score_text(
            query=q,
            tokens=tokens,
            searchable_text=searchable,
            priority_text=priority,
            tier_weight=tier_weights.get(fm.credibility_tier, 1.0),
        )
        if score >= threshold:
            linked_claims = claims_by_entry.get(fm.id, [])
            first_claim = linked_claims[0] if linked_claims else None
            candidates.append(
                SearchResultItem(
                    kind="entry",
                    id=fm.id,
                    entry_id=fm.id,
                    title=fm.title,
                    domain=fm.domain,
                    status=fm.status,
                    text=_make_excerpt(entry.body),
                    quote_span=first_claim.quote_span if first_claim else None,
                    quote_verified=first_claim.quote_verified if first_claim else False,
                    source_url=fm.sources[0].url,
                    credibility_tier=fm.credibility_tier,
                    as_of=fm.as_of,
                    score=score,
                )
            )

    candidates.sort(key=lambda item: (-item.score, item.id))
    ranked = candidates[:limit]
    return SearchResponse(
        query=q,
        abstain=len(ranked) == 0,
        threshold=threshold,
        total=len(ranked),
        results=ranked,
    )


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
    main {
      max-width: 1200px;
      margin: 0 auto;
      padding: 1.25rem;
      display: grid;
      gap: 1.25rem;
    }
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
    button {
      background: var(--accent);
      color: #071024;
      font-weight: 600;
      border: none;
      cursor: pointer;
    }
    button:hover { opacity: 0.92; }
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
    }
    .badge {
      padding: 0.1rem 0.45rem;
      border-radius: 0.25rem;
      background: var(--bg);
      border: 1px solid var(--border);
      font-weight: 600;
    }
    .badge.verified { border-color: var(--ok); color: var(--ok); }
    .badge.pending { border-color: var(--warn); color: var(--warn); }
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
    }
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

  <main>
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
      <button type="submit">Search</button>
    </form>

    <section id="search-results-section" style="display:none;">
      <h2>Search Results</h2>
      <div id="search-results"></div>
    </section>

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

    <section>
      <h2>Lineage &amp; Dependency Graph</h2>
      <div style="margin-bottom: 0.75rem;">
        <input
          id="graph-entity-filter"
          type="search"
          placeholder="Filter graph by entity (e.g. nist-fips-203-ml-kem)..."
          style="width: 100%; max-width: 420px;"
        />
      </div>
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

    function verificationBadge(verified) {
      return verified
        ? '<span class="badge verified">quote_verified: true</span>'
        : '<span class="badge pending">quote_verified: false (pending)</span>';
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
      const domain = document.getElementById("domain-filter").value;
      const tier = document.getElementById("tier-filter").value;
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
            <div class="card clickable" onclick="loadEntryDetail('${escapeHtml(fm.id)}')">
              <div class="meta">
                <span class="badge">
                  ${escapeHtml(fm.credibility_tier)} (${escapeHtml(fm.credibility_score)})
                </span>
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
                  <span class="badge">${escapeHtml(c.credibility_tier)}</span>
                  ${verificationBadge(c.quote_verified)}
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
            <span class="badge">
              ${escapeHtml(fm.credibility_tier)} (${escapeHtml(fm.credibility_score)})
            </span>
            <span class="badge">${escapeHtml(fm.domain)}</span>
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
      const section = document.getElementById("search-results-section");
      const container = document.getElementById("search-results");
      if (!q) {
        section.style.display = "none";
        loadEntries();
        return;
      }
      section.style.display = "block";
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
          const thr = escapeHtml(data.threshold);
          const qText = escapeHtml(data.query);
          container.innerHTML =
            `<div class="abstain-banner">` +
            `Abstained: no grounded results met threshold (${thr}) for "${qText}".</div>`;
          return;
        }
        container.innerHTML = data.results.map(r => `
          <div class="card clickable" onclick="loadEntryDetail('${escapeHtml(r.entry_id)}')">
            <div class="meta">
              <span class="badge">${escapeHtml(r.kind)}</span>
              <span class="badge">${escapeHtml(r.credibility_tier)}</span>
              <span class="badge">${escapeHtml(r.domain)}</span>
              <span class="badge">score: ${escapeHtml(r.score)}</span>
              ${verificationBadge(r.quote_verified)}
              <span>as_of ${escapeHtml(r.as_of)}</span>
            </div>
            <strong>${escapeHtml(r.title)}</strong>
            <div style="margin-top:0.35rem;">${escapeHtml(r.text)}</div>
            ${r.quote_span ? `<blockquote>${escapeHtml(r.quote_span)}</blockquote>` : ""}
            <div class="meta" style="margin-top:0.4rem;">
              <a href="${escapeHtml(r.source_url)}" target="_blank" rel="noopener noreferrer">
                ${escapeHtml(r.source_url)}
              </a>
            </div>
          </div>
        `).join("");
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error running search.</div>';
      }
    }

    async function loadGraph() {
      const entity = document.getElementById("graph-entity-filter").value.trim();
      const url = entity ? `/api/graph?entity=${encodeURIComponent(entity)}` : "/api/graph";
      const tbody = document.getElementById("graph-tbody");
      try {
        const res = await fetch(url);
        const data = await res.json();
        if (!data.edges.length) {
          tbody.innerHTML = '<tr><td colspan="5">No matching edges.</td></tr>';
          return;
        }
        tbody.innerHTML = data.edges.map(e => `
          <tr>
            <td>${escapeHtml(e.source)}</td>
            <td><span class="badge">${escapeHtml(e.relation)}</span></td>
            <td>${escapeHtml(e.target)}</td>
            <td>
              <a href="#" onclick="loadEntryDetail('${escapeHtml(e.entry_id)}'); return false;">
                ${escapeHtml(e.entry_id)}
              </a>
            </td>
            <td>${escapeHtml(e.as_of)}</td>
          </tr>
        `).join("");
      } catch (err) {
        tbody.innerHTML = '<tr><td colspan="5">Error loading graph.</td></tr>';
      }
    }

    document.getElementById("search-form").addEventListener("submit", runSearch);
    document.getElementById("domain-filter").addEventListener("change", () => {
      loadEntries();
      if (document.getElementById("search-input").value.trim()) runSearch();
    });
    document.getElementById("tier-filter").addEventListener("change", () => {
      loadEntries();
      if (document.getElementById("search-input").value.trim()) runSearch();
    });
    document.getElementById("graph-entity-filter").addEventListener("input", loadGraph);

    loadHealth();
    loadEntries();
    loadGraph();
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def explorer_home() -> HTMLResponse:
    """Serve the single-page grounded PQC Knowledge Base Explorer."""
    return HTMLResponse(content=_EXPLORER_HTML)
