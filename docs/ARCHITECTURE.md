# Architecture Specification — Post-Quantum Cryptography Curated Knowledge Base

**Repository**: `post-quantum-cryptography-curated-kb` (public GitHub repository, canonical source of truth)  
**Status**: Approved Architecture v1.0  
**As Of**: `2026-12-06`

---

## 1. System Overview & Design Principles

`post-quantum-cryptography-curated-kb` is a provenance-first, fail-closed, continuously curated knowledge base for Post-Quantum Cryptography (PQC). Every curated fact is anchored to an immutable raw source snapshot (SHA-256 keyed in Cloudflare R2) and a verbatim `quote_span`.

Core principles:
1. **GitHub as Canonical Source of Truth**: All curated Markdown entries, atomic claims, lineage graph edges, credibility rubrics, and source registries live in this public GitHub repository.
2. **Fail-Closed Provenance**: No hash, timestamp, or quote verification flag may ever be fabricated. Automated curation sets `quote_verified: true` only after deterministic verification against the archived R2 snapshot.
3. **Zero-Token Watch, Fresh-Context Curation**: Daily source monitoring runs deterministically with 0 LLM tokens; LLM curation runs in a **Ralph Loop** (1 queue item per fresh context window) to prevent context rot and hallucination.
4. **Hybrid Scheduled + On-Demand Execution**: Every pipeline stage (`watch`, `curate`, `audit`) runs both on a fixed cadence and on-demand across 4 surfaces (CLI, GitHub Actions, MCP, and macOS Desktop App) with granular targeting.
5. **$0-Until-Scale Infrastructure**: Built on free-tier/unlimited public infrastructure (GitHub Repo & Releases, Cloudflare R2, Hugging Face Datasets, Cloudflare Pages, optional Cloudflare Worker).

---

## 2. Domain Scope & Credibility Rubric

### 2.1 PQC Domain Scope (`EntryDomain`)

All KB entries and source registry feeds map to one of six canonical domains:

| Domain | Scope |
| :--- | :--- |
| `standards` | Finalized & draft standards (NIST FIPS 203/204/205, IETF PQUIP/LAMPS/TLS, NSA CNSA 2.0, BSI, ANSSI) |
| `algorithms` | Mathematical primitives, parameter sets, key/signature sizes, lattice/hash/code/isogeny designs |
| `implementations` | Production libraries & releases (`liboqs`, OpenSSL, BoringSSL, AWS-LC, PQClean, HSMs) |
| `vulnerabilities` | Cryptanalysis breaks, side-channel attacks, implementation CVEs (NVD, IACR ePrint, arXiv `cs.CR`) |
| `compliance` | Regulatory mandates, migration deadlines, sector circulars (RBI, CERT-In, ENISA, DORA, OMB M-23-02) |
| `migration` | Crypto-agility patterns, hybrid key exchange, certificate/PKI transition playbooks (Cloudflare, IETF) |

### 2.2 T1–T4 Credibility Rubric (`config/credibility.yaml`)

Candidate items are scored deterministically on a `0–100` scale (clamped) using `src/pqc_kb/credibility.py`:

| Tier | Description | `base_score` | `auto_qualify` | Examples |
| :--- | :--- | :---: | :---: | :--- |
| **T1** | Primary standards bodies, national cyber agencies & regulators | `90` | `true` | NIST CSRC, IETF RFCs/WG drafts, NSA CNSA 2.0, BSI, ANSSI, RBI, CERT-In, ENISA |
| **T2** | Preprints, vendor engineering blogs & unverified advisories | `60` | `false` | arXiv (`cs.CR`, `quant-ph`), IACR ePrint (unreviewed), vendor blogs |
| **T3** | Production OSS crypto maintainers & vulnerability databases | `75` | `true` | `open-quantum-safe/liboqs`, `openssl/openssl`, `google/boringssl`, `aws/aws-lc`, NVD CVE API |
| **T4** | Peer-reviewed venues & major production deployment postmortems | `80` | `true` | IACR CRYPTO/EUROCRYPT/CHES, Cloudflare PQC engineering reports |

- **Publish threshold**: `min_publish_score: 70` (or `auto_qualify: true`).
- **Bonuses** (configurable in `config/credibility.yaml`): `peer_reviewed: +15`, `cryptanalysis_on_standard: +20`, `cited_by_t1: +15`, `reproducible_poc: +10`.
- **Penalties**: `unverified_preprint: -10`, `vendor_marketing: -20`, `stale_draft: -15`.

---

## 3. Canonical Artifact & Index Schemas

### 3.1 Curated Entries (`kb/entries/<domain>/<slug>.md`)

Each entry is a UTF-8 Markdown file with strict YAML frontmatter validated by `EntryFrontmatter`:
- `id` (`str`): Unique slug (e.g., `nist-fips-203-ml-kem`).
- `title` (`str`), `domain` (`EntryDomain`), `status` (`active | draft | superseded | retracted`).
- `credibility_tier` (`T1 | T2 | T3 | T4`), `credibility_score` (`0..100`).
- `as_of`, `published_at`, `last_verified_at` (ISO date strings).
- `supersedes` (`list[str]`), `superseded_by` (`str | null`), `tags` (`list[str]`).
- `sources` (`list[SourceRef]`, `min_length=1`):
  - `url`, `sha256` (`str | null`), `snapshot_status` (`"archived" | "pending"`), `r2_key` (`str | null`), `fetched_at` (`str | null`), `doc_type` (`pdf | html | rfc_txt | json | markdown | github_release`).

### 3.2 Atomic Claims (`kb/claims.jsonl`)

One JSON object per line validated by `AtomicClaim`:
- `claim_id`, `entry_id` (must resolve to an entry in `kb/entries/`), `subject_entity`, `predicate`, `claim_text`.
- `quote_span` (`str`): Exact verbatim excerpt from the primary source.
- `quote_verified` (`bool`, default `false`): **Fail-closed** — `true` only when verified against the R2 snapshot identified by `source_sha256` / `r2_key`.
- `source_url`, `source_sha256` (`str | null`), `r2_key` (`str | null`), `credibility_tier`, `status`, `as_of`.

### 3.3 Lineage & Dependency Graph (`kb/graph.json`)

Validated by `GraphDocument` containing `as_of` and `edges` (`list[GraphEdge]`):
- `source`, `target`, `relation` (`supersedes | implements | mandates | breaks | migrates_from | references`), `entry_id` (must resolve to `kb/entries/`), `as_of`.

### 3.4 Compiled Search Index (`pqc_kb.sqlite`) & Parquet Backup

- **SQLite Hybrid Index (`pqc_kb.sqlite`)**: Built from `kb/` and distributed compressed (`pqc_kb.sqlite.gz`) via GitHub Releases (never committed to git).
  - **Lexical**: SQLite `FTS5` over entry titles, bodies, tags, and atomic claims.
  - **Vector**: `sqlite-vec` 384-dimensional embeddings generated with `BAAI/bge-small-en-v1.5`.
  - **Hybrid Ranking** (`config/retrieval.yaml`): Reciprocal Rank Fusion (`rrf_k: 60`) weighted by `tier_weights` (`T1: 1.3`, `T2: 1.0`, `T3: 1.15`, `T4: 1.2`), with `abstain_threshold: 0.35` to refuse low-confidence answers.
- **Parquet Backup**: Exported tables (`entries.parquet`, `claims.parquet`, `graph_edges.parquet`, embeddings) pushed to Hugging Face Datasets for DuckDB-queryable analytics and disaster recovery.

---

## 4. Scheduled + On-Demand Hybrid Ralph Loop

### 4.1 Scheduled Cadence

```text
Daily Watch (GH Actions, 02:00 UTC, 0 LLM tokens)
  └─> Polls sources/registry.yaml adapters (rss, ietf_datatracker, arxiv_api,
      github_releases, nvd_cve, html_watch) -> hashes & archives raw bytes to R2
      -> appends new QueueItems to queue/inbox.jsonl
        │
        ▼
Weekly Ralph Curation (Local Mac, launchd)
  └─> Pops 1 item per fresh context iteration -> scores credibility -> extracts
      EntryFrontmatter + AtomicClaims + GraphEdges -> verifies verbatim quote_span
      against R2 snapshot (fail-closed) -> updates kb/ & queue/ralph_state.json
        │
        ▼
Monthly Staleness & Contradiction Audit (Local Mac, launchd)
  └─> Re-verifies active entries/drafts, checks superseded standards/CVEs,
      flags contradictions & stale drafts -> opens PR for human review
```

### 4.2 On-Demand Execution Across All 4 Surfaces

Every mode (`watch`, `curate`, `audit`) can be triggered on-demand from four surfaces, all backed by the same `OnDemandRunConfig` contract:

1. **Local CLI**: `pqc-kb run <watch|curate|audit> [options]`
   - Direct execution from terminal or scripts with `--dry-run` preview and `--publish` opt-in.
2. **GitHub Actions (`workflow_dispatch`)**:
   - Cloud execution for `watch`, index compilation (`pqc_kb.sqlite.gz` release), Hugging Face Parquet sync, and Cloudflare Pages deploy.
3. **MCP Trigger Tools** (`trigger_watch`, `trigger_curation`, `trigger_audit`):
   - Exposed via the local MCP server for AI agents with **strict guardrails**:
     - Per-tool rate-limiting / cooldown window.
     - Mandatory `--dry-run` preview mode before mutating runs.
     - **Branch-only mutation**: MCP triggers are forbidden from passing `--publish`; they may only commit to a feature branch / PR.
4. **macOS Desktop Control App (Phase 5)**:
   - **Stack**: Tauri v2 (React/TypeScript UI + Rust native shell).
   - **UX**: Native macOS menu bar tray + Dock window.
   - **Capabilities**:
     - Live subprocess log streaming for `pqc-kb run ...` and `pqc-kb validate`.
     - Visual editor for `config/*.yaml` and `sources/registry.yaml`.
     - Live status monitor reading `queue/.ralph.lock` and `queue/ralph_state.json`.
     - One-click `launchd` schedule toggle (enable/disable weekly curate & monthly audit).
     - Remote `gh workflow run` trigger for GitHub Actions `workflow_dispatch`.
     - **macOS Keychain secret management**: Stores R2, Hugging Face, and LLM API credentials in Keychain Services — never plaintext `.env`.

### 4.3 Granular Targeting (`OnDemandRunConfig`)

All 4 surfaces support either a full sweep or scoped targeting:
- `--source <id>`: Target a single source in `sources/registry.yaml` (e.g., `--source nist-csrc`).
- `--url <direct-url>`: Ingest/curate a specific URL directly.
- `--domain <domain>`: Filter to one of the 6 PQC domains.
- `--entry <entry-id>`: Target a specific entry for re-curation or audit.
- `--max-items <N>`: Bounded batch size (`1 <= N <= 100`, default `10`).

### 4.4 Concurrency & Mutation Safety

- **CI Concurrency**: GitHub Actions workflows use a `concurrency` group keyed by workflow/ref (`cancel-in-progress: false` for mutating syncs) to serialize `queue/inbox.jsonl` updates and Release uploads.
- **Local Lock**: Local `curate` and `audit` runs acquire `queue/.ralph.lock` (PID + timestamp + mode) and record active state in `queue/ralph_state.json`.
- **Branch/PR-First Mutation**: On-demand `curate` and `audit` runs create/commit to a feature branch and open a PR by default. Direct commits to `main` require explicit `--publish` (disallowed for MCP triggers).
- **Fail-Closed Quote Verification**: Any `AtomicClaim` whose `quote_span` cannot be matched against the SHA-256-verified R2 snapshot remains `quote_verified: false` and is blocked from auto-publishing.

---

## 5. External $0-Until-Scale Storage & Cost Ceiling Matrix

| Component | Role | Free Tier / Quota | Cost Ceiling Strategy |
| :--- | :--- | :--- | :--- |
| **GitHub Repo** | Canonical `kb/`, `config/`, `sources/`, `queue/`, `src/` | Unlimited for public repos | Keep binaries/SQLite out of git; Markdown/JSONL only |
| **GitHub Releases** | Hosts compiled `pqc_kb.sqlite.gz` + checksums | Unlimited public release assets | 1 rolling/tagged release per index build |
| **Cloudflare R2** | Immutable raw source snapshots (`pdf`, `html`, `rfc_txt`, `json`) | 10 GB storage/mo, **0 egress fees** | Content-addressed by `sha256` (`r2_key`); deduplicated |
| **Hugging Face Datasets** | Parquet/JSONL backup + 384-dim embeddings | Unlimited public datasets | DuckDB-queryable mirror for analytics & recovery |
| **Cloudflare Pages** | Static KB explorer & graph viewer | Unlimited bandwidth, 500 builds/mo | Pure static build from `kb/` + `graph.json` |
| **Cloudflare Worker (Optional)** | Lightweight Q&A / search proxy | 100,000 requests/day | Optional; rate-limited + abstains below `0.35` |

---

## 6. Five-Phase Implementation Roadmap

- **Phase 1 — Foundation & Schema Contract** *(Current)*:
  - `pyproject.toml`, `pqc_kb` package (`schemas.py`, `credibility.py`, `loader.py`, `cli.py`), `config/*.yaml`, `sources/registry.yaml`, 5 seed entries + claims + graph, `AGENTS.md`, `docs/ARCHITECTURE.md`, and full `pytest` + `ruff` + `basedpyright` gate.
- **Phase 2 — Watch Adapters & R2 Snapshot Archiver**:
  - Implement source adapters (`rss`, `ietf_datatracker`, `arxiv_api`, `github_releases`, `nvd_cve`, `html_watch`), SHA-256 deduplication, Cloudflare R2 uploader, and GitHub Actions Daily Watch workflow (`02:00 UTC`).
- **Phase 3 — Ralph Loop Curation, Audit & Fail-Closed Verifier**:
  - Implement local `queue/.ralph.lock` manager, 1-item-per-iteration curation runner, deterministic `quote_span` verifier against R2 snapshots, monthly staleness/contradiction audit, and branch/PR automation.
  - **Phase 3B (Autonomous Curation Engine)**: Extends `run_curate` with anchor-preserving parsing, fresh-context LLM structured extraction (`ExtractionResult`), `rapidfuzz` span alignment, 2-layer jurisdictional stance divergence (`AGREE`/`DIVERGE`/`CONTRADICTION`), and `VerificationScorecard`-gated PRs — see [ADVANCED_FEATURES_SPEC.md](ADVANCED_FEATURES_SPEC.md).
- **Phase 4 — Hybrid Index, MCP Server & Static Explorer**:
  - Build `pqc_kb.sqlite` (`FTS5` + `sqlite-vec` `BAAI/bge-small-en-v1.5`), GitHub Releases publisher, Hugging Face Parquet exporter, MCP server (`search_kb`, `get_entry`, `trigger_watch`, `trigger_curation`, `trigger_audit` with guardrails), and Cloudflare Pages static explorer.
- **Phase 5 — macOS Desktop Control App**:
  - Build Tauri v2 (React/TS + Rust) menu bar + Dock app with live subprocess log streaming, config/registry editor, `.ralph.lock` & `ralph_state.json` monitor, `launchd` schedule toggle, `gh workflow run` trigger, and macOS Keychain secret storage.
