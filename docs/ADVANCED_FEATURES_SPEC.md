# Advanced Features Specification — Autonomous LLM Ralph Curation Engine & PQC Standards Matrix

**Repository**: `post-quantum-cryptography-curated-kb`  
**Status**: Approved Specification v1.0 (Phase 3B Blueprint)  
**As Of**: `2026-12-06`  
**Companion To**: [ARCHITECTURE.md](ARCHITECTURE.md)

---

## 1. Executive Summary & Persona Alignment

`post-quantum-cryptography-curated-kb` already provides a deterministic watch-and-archive pipeline (`pqc-kb run watch`), T1–T4 credibility scoring (`src/pqc_kb/credibility.py`), fail-closed quote verification (`src/pqc_kb/verify/grounding.py`), a SQLite `FTS5` + `sqlite-vec` hybrid index (`src/pqc_kb/index/build.py`), and a FastAPI Explorer (`src/pqc_kb/api.py`). However, `src/pqc_kb/ralph/curate.py` currently stops at inbox filtering, credibility scoring, and writing raw JSON payloads to `queue/staging/`.

This specification defines **Phase 3B: Autonomous LLM Ralph Curation Engine** and establishes the correlated PQC standards & timelines baseline as of **December 6, 2026**. It bridges raw archived snapshots (`LocalSnapshotStore` / `R2SnapshotStore`) to verified `kb/entries/<domain>/<slug>.md`, `kb/claims.jsonl`, and `kb/graph.json` artifacts on a **$0-until-scale** stack without sacrificing fail-closed provenance.

### Persona Alignment

| Persona | Primary Needs | How Phase 3B & Standards Matrix Serve Them |
| :--- | :--- | :--- |
| **Coding & Security Agents** (MCP / CLI / Hybrid Index) | Machine-verifiable facts with zero hallucinated OIDs, cipher suites, or deadlines; low-confidence abstention (`abstain_threshold: 0.35`). | Every extracted `AtomicClaim` carries a `QuoteAnchor` + fail-closed `quote_verified: bool` checked deterministically against R2 snapshots before indexing into `pqc_kb.sqlite`. |
| **Enterprise & Indian Fintech PQC Migration Engineers** (RBI, CERT-In, DORA, ENISA) | Actionable cipher/cert parameters (`X25519MLKEM768`, `mlkem768x25519-sha256`, composite X.509) and clarity on conflicting regional mandates. | Correlated IETF/NIST/BSI/ANSSI/CNSA 2.0 timelines plus `JurisdictionalStance` modeling allow engineers to design crypto-agile, profile-switchable deployments (e.g., hybrid for EU/India-global interop vs. pure PQC for US NSS). |
| **Compliance & Audit Teams** | Immutable audit trail, zero unverified claims in `main`, clear distinction between genuine contradictions and regulatory divergence. | `VerificationScorecard` gates every PR; `DIVERGE` vs. `CONTRADICTION` classification prevents false-positive compliance alerts across jurisdictions; `SupersessionProposal` tracks deprecated drafts/algorithms. |

---

## 2. Correlated Credible PQC Standards & Timelines (as of 2026-12-06)

> **Provenance Note**: All dates, RFC/FIPS identifiers, and URLs in this section are strictly grounded in verified research output (`#29`). Where search output emitted only a redirect rather than a canonical URL, the canonical URL is explicitly omitted rather than guessed.

### 2.1 NIST PQC Standards & Migration Roadmap

| Standard / Document | Algorithm / Scope | Status (as of 2026-12-06) | Key Dates & Milestones | Observed Canonical URL |
| :--- | :--- | :--- | :--- | :--- |
| **FIPS 203** | **ML-KEM** (CRYSTALS-Kyber: 512, 768, 1024; 768 baseline) | Active / Published | Published **2024-08-13** | *(omitted — redirect only in search output)* |
| **FIPS 204** | **ML-DSA** (CRYSTALS-Dilithium: 44, 65, 87) | Active / Published | Published **2024-08-13** | *(omitted — redirect only in search output)* |
| **FIPS 205** | **SLH-DSA** (SPHINCS+: 12 SHA-2/SHAKE parameter sets) | Active / Published | Published **2024-08-13** | *(omitted — redirect only in search output)* |
| **FIPS 206 / FN-DSA** | **FN-DSA** (FALCON; FFT over NTRU-Lattice) | In Development / Draft (submitted for formal clearance/approval) | Drafted; standardization work continued through 2025–2026 | *(omitted — redirect only in search output)* |
| **HQC** | **Hamming Quasi-Cyclic** (code-based backup KEM) | Selected as Round 4 backup; FIPS draft under development | Selected **2025-03-11** | *(omitted — redirect only in search output)* |
| **NIST IR 8547** | *Transition to Post-Quantum Cryptography Standards* | Final Published | Published **Oct 2026**; RSA/ECDSA/EdDSA/DH **deprecated after 2030-12-31**, **disallowed after 2035-12-31** (across standard key sizes). Aligns with EO 14412 & OMB M-26-15 (HVAs: KEM by **2030-12-31**, signatures by **2031-12-31**). Hybrid KEMs permitted during & post-transition. | *(omitted — redirect only in search output)* |

### 2.2 IETF Standards (PQUIP, TLS, SSH, LAMPS)

| Working Group / Area | Spec / Draft | Status & Date | Key Technical Details | Observed Canonical URL |
| :--- | :--- | :--- | :--- | :--- |
| **PQUIP** | **RFC 9794** (*Terminology for PQ Traditional Hybrid Schemes*) | Published **Jun 2025** | Defines PQ/Traditional (PQ/T) hybrid scheme & component algorithms | https://www.rfc-editor.org/info/rfc9794 |
| **PQUIP** | **RFC 9955** (*Hybrid Signature Spectrums*) | Published **Jul 2026** | Hybrid signature design patterns, non-separability, and simultaneous verification (SV) | https://www.rfc-editor.org/info/rfc9955 |
| **PQUIP** | **RFC 9958** (*Post-Quantum Cryptography for Engineers*) | Published **Jun 2026** | Key/signature size bloat, packet fragmentation, HNDL threat, crypto-agility | https://www.rfc-editor.org/info/rfc9958 |
| **TLS** | **RFC 9954** (*Hybrid Key Exchange in TLS 1.3*) | Published **Jul 2026** | Architectural framework for hybrid key exchange in TLS 1.3 | https://www.rfc-editor.org/info/rfc9954 |
| **TLS** | **RFC 10024** (*PQ/T Hybrid Key Agreement Mechanisms for TLS 1.3*, ex-`draft-ietf-tls-ecdhe-mlkem`) | Published **2026-08-10** (Standards Track) | Defines `X25519MLKEM768` (IANA `0x11EC` / 4588, Recommended=`Y`), `SecP256r1MLKEM768`, `SecP384r1MLKEM1024`; obsoletes `X25519Kyber768Draft00` (`0x6399`) | https://www.rfc-editor.org/info/rfc10024 |
| **SSH** | **RFC 10042** (*PQ/T Hybrid Kex with ML-KEM for SSH*, ex-`draft-ietf-sshm-mlkem-hybrid-kex-10`) | Published **2026-08-31** (Informational) | Defines `mlkem768x25519-sha256`, `mlkem768nistp256-sha256`, `mlkem1024nistp384-sha384` | https://www.rfc-editor.org/info/rfc10042 |
| **LAMPS** | **RFC 9881** (ex-`draft-ietf-lamps-dilithium-certificates`) | Published **Oct 2025** | X.509 algorithm identifiers & formats for ML-DSA | https://www.rfc-editor.org/info/rfc9881 and https://datatracker.ietf.org/doc/draft-ietf-lamps-dilithium-certificates/ |
| **LAMPS** | **RFC 9935** (X.509 ML-KEM) | Published **Mar 2026** | X.509 algorithm identifiers & SubjectPublicKeyInfo (SPKI) for ML-KEM | https://www.rfc-editor.org/info/rfc9935 |
| **LAMPS** | `draft-ietf-lamps-x509-slhdsa` | Active WG Internet-Draft (Standards Track) | X.509 algorithm identifiers for SLH-DSA (FIPS 205) | https://datatracker.ietf.org/doc/draft-ietf-lamps-x509-slhdsa/ |
| **LAMPS** | `draft-ietf-lamps-pq-composite-sigs` | IESG Approved / Protocol Action Announced (Proposed Standard) | Composite ML-DSA + RSA-PSS/PKCS1v1.5/ECDSA/Ed25519/Ed448 | https://datatracker.ietf.org/doc/draft-ietf-lamps-pq-composite-sigs/ |
| **LAMPS** | `draft-ietf-lamps-pq-composite-kem` | IESG Approved / In RFC Editor Queue (Proposed Standard) | Composite ML-KEM + RSA-OAEP/ECDH/X25519/X448 | https://datatracker.ietf.org/doc/draft-ietf-lamps-pq-composite-kem/ |

*(Related active LAMPS ecosystem drafts observed: `draft-ietf-lamps-certdiscovery`, `draft-reddy-lamps-x509-pq-commit`, `draft-liu-lamps-cmp-pqc-algorithms`.)*

### 2.3 Jurisdictional Divergence Matrix (NSA CNSA 2.0 vs. NIST vs. BSI vs. ANSSI)

| Authority | Hybrid vs. Pure PQC Stance | Preferred Algorithms / Parameters | Key Deadlines & Milestones | Observed Canonical URL |
| :--- | :--- | :--- | :--- | :--- |
| **NSA CNSA 2.0** (US NSS) | **Pure PQC preferred** (treats transitional hybrids as operational overhead/complexity for National Security Systems) | `ML-KEM-1024`, `ML-DSA-87`, `LMS`/`XMSS` (SP 800-208), `AES-256`, `SHA-384`/`SHA-512` | **2027-01-01**: Mandatory for new NSS acquisitions. **2030-12-31**: Legacy phase-out & exclusive use for sw/fw signing & networking. **2031-12-31**: Broad NSS mandate. **2033**: Exclusive use for OS, browsers/servers/cloud, constrained devices. **2035**: NSM-10 completion. | *(omitted — redirect only in search output)* |
| **NIST** (US Civilian) | **Permissive / Transitional** (allows hybrids during and post-transition) | ML-KEM (`ML-KEM-768` baseline), ML-DSA, SLH-DSA | **2030-12-31**: Classical deprecation; **2035-12-31**: Disallowance (NIST IR 8547) | *(omitted — redirect only in search output)* |
| **BSI (Germany)** `TR-02102-1` (v2025-01, v2026-01) | **Mandatory / Strongly Favors Hybrid** (120-bit minimum baseline; pure PQC discouraged for general use) | ML-KEM, FrodoKEM (advises against Classic McEliece for new dev); ML-DSA, SLH-DSA, XMSS, LMS | **End 2030**: Classified / very high protection cut-off. **2031-12-31**: Classical-only key agreement deprecated (hybrid required). **2035-12-31**: Classical signature transition horizon. | https://www.bsi.bund.de |
| **ANSSI (France)** | **Mandatory Hybridization** (hedges against immature PQC math or implementation flaws) | NIST primitives in hybrid mode; open to FrodoKEM / SLH-DSA | **2027**: Stops qualifying/certifying security products without PQC. **2030**: High-risk critical infrastructure migrated; exclusive PQC procurement. | *(omitted — redirect only in search output)* |

**Architectural Implication**: Multinational enterprises and regulated Indian fintechs serving global corridors cannot treat "Pure ML-KEM-1024" vs. "Hybrid X25519MLKEM768" as a factual contradiction in the KB. Both are valid, authoritative stances scoped to different jurisdictions and applicability profiles.

---

## 3. Autonomous LLM Ralph Curation Engine — Architecture & Functional Spec

### 3.1 End-to-End 5-Stage Pipeline

```text
queue/inbox.jsonl + R2/Local Snapshot (SHA-256)
  │
  ▼
[Stage 1: Anchor-Preserving Parser] ──> ParsedDocument (pages/sections + QuoteAnchors)
  │
  ▼
[Stage 2: Fresh-Context Ralph Loop] ──> 1 QueueItem per fresh LLM context (under RalphLock)
  │
  ▼
[Stage 3: Structured Extraction]    ──> ExtractionResult (Entry + Claims + Edges + Stances + Supersessions)
  │
  ▼
[Stage 4: Fail-Closed Verification] ──> rapidfuzz + exact span check + 2-Layer Divergence Gate -> VerificationScorecard
  │
  ▼
[Stage 5: Branch/PR-First Publish]  ──> Feature branch + gh pr create / create-pull-request + Scorecard in PR body
```

#### Stage 1: Anchor-Preserving Parser (`src/pqc_kb/ralph/parsers.py`)
Converts raw snapshot bytes (`DocType`: `pdf | html | rfc_txt | json | markdown | github_release`) retrieved from `SnapshotStore` into normalized text blocks paired with deterministic `QuoteAnchor` coordinates:
- **PDF (`pdf`)**:
  - Primary: **`pymupdf4llm`** (`pymupdf4llm.to_markdown(path, page_chunks=True)`) returning deterministic per-page dicts (`metadata["page"]`, `text`) that preserve tables and header hierarchy.
  - Pure-Python Fallback: **`pypdf`** (`PdfReader(path).pages`) when native MuPDF bindings are unavailable.
  - Multi-format Fallback: **`markitdown`** (`result.text_content`) for heterogeneous documents where layout tables are non-critical.
- **IETF RFC HTML / XML-v3 (`html`, `rfc_txt`)**:
  - For `rfc-editor.org` HTML (RFC 7992 XML v3 format), use **`beautifulsoup4`** (`soup.select("[id^=section-]")`) to preserve stable `#section-*` anchor IDs alongside section text.
  - For plain-text RFCs (`rfc_txt`), split on canonical section headings (`^\d+(\.\d+)*\.\s+`) and record `section_id` + character offsets.
- **General Web HTML (`html`)**:
  - Use **`trafilatura`** (`output_format="markdown"` or `"xml"`) to strip navigation/footer boilerplate while preserving headings and paragraph offsets.
- **Structured Feeds (`json`, `markdown`, `github_release`)**:
  - Deterministic key-path or Markdown heading extraction with zero external parser dependencies.

#### Stage 2: Fresh-Context Ralph Loop (`src/pqc_kb/ralph/curate.py`)
Extends `run_curate(root: Path, config: OnDemandRunConfig) -> CurateReport`:
1. Acquires `RalphLock(root, mode="curate")` (unless `config.dry_run=True`), guarding `queue/.ralph.lock`.
2. Pops **at most 1 `QueueItem` per fresh LLM invocation** (up to `config.max_items`, `1 <= N <= 100`) — zero cross-item conversation history is carried between items, eliminating context rot.
3. Runs deterministic `score_candidate(item.tier, [], credibility_config)` *before* any LLM call (`0` LLM tokens spent on rejected items).
4. Resolves the raw snapshot from `LocalSnapshotStore` or `R2SnapshotStore` using `item.r2_key` / `item.sha256`. If the snapshot is missing and cannot be fetched/verified, the item fails closed (`errors.append(...)`) without invoking an LLM.

#### Stage 3: Structured Extraction (`src/pqc_kb/ralph/extractor.py`)
Uses **`instructor`** + **Pydantic v2** `response_model=ExtractionResult` with automatic validation-error self-correction retries (max `2` retries per item):
- Prompts receive only the parsed `QuoteAnchor`-tagged chunks for the single `QueueItem` plus existing KB entry IDs/titles (for `supersedes` / `GraphEdge` linking).
- Every extracted `AtomicClaim` must cite a `QuoteAnchor` (`section_id` or `page`, `char_start`, `char_end`) and a verbatim `quote_span`.
- Policy/mandate claims emit `JurisdictionalStance` metadata (`jurisdiction`, `authority`, `deontic_modality`, `applicability`, `effective_date`).
- If the document obsoletes or updates an existing KB entry (e.g., RFC 10024 obsoleting `X25519Kyber768Draft00`), the extractor emits a `SupersessionProposal` for human/audit review rather than silently mutating historical entries.

#### Stage 4: Fail-Closed Verification Gate (`src/pqc_kb/verify/grounding.py` + `divergence.py`)
1. **Verbatim & Fuzzy Span Alignment**:
   - First runs existing deterministic `verify_quote_span(claim.quote_span, snapshot_text)`.
   - If whitespace-normalized exact match fails (e.g., PDF line-wrap hyphenation or table spacing), runs **`rapidfuzz.fuzz.partial_ratio_alignment(norm_quote, norm_snapshot)`** to locate `ScoreAlignment(score, dest_start, dest_end)`.
   - **Critical `rapidfuzz` Safeguards** (per `#28`):
     * Never pass `processor=utils.default_process` directly for offset slicing without explicit raw-index mapping, because `default_process` shifts character indices.
     * Needles `<= 64` chars use exhaustive sliding-window alignment, whereas needles `> 64` chars use an LCS heuristic; therefore, post-trim boundary tokens and require `score >= 95.0` **plus** deterministic re-verification of the aligned raw slice before setting `quote_verified = True`.
   - **Fail-Closed Rule**: Any claim failing alignment keeps `quote_verified = False`, blocks auto-publishing, and is recorded in `VerificationScorecard.unverified_claim_ids`.
2. **Two-Layer Contradiction vs. Jurisdictional Stance Divergence**:
   - **Layer 1 — Jurisdiction & Applicability Scoping**: Claims sharing `(subject_entity, predicate)` are partitioned by `(jurisdiction, applicability, timeline_window)` from `JurisdictionalStance`.
   - **Layer 2 — Stance Classification (`AGREE | DIVERGE | SILENT | CONTRADICTION`)**:
     * Differing `claim_text` or deontic modalities (`MANDATORY` vs. `DISCOURAGED`) across **disjoint jurisdictions** (e.g., `US-NSS` / NSA CNSA 2.0 pure PQC vs. `DE` / BSI TR-02102-1 hybrid) are classified as **`DIVERGE`** (informational, non-blocking).
     * Incompatible deontic obligations (`OBLIGATION` vs. `PROHIBITION`) or conflicting factual values within **overlapping** `(jurisdiction, applicability, timeline_window)` emit a hard **`CONTRADICTION`** (`ContradictionWarning`), blocking auto-publish until resolved.

#### Stage 5: Branch/PR-First Auto-Publishing with Claim Verification Scorecard
- **Default (`branch_mode = not config.publish`)**:
  - Writes verified `kb/entries/<domain>/<slug>.md`, appends verified claims to `kb/claims.jsonl`, merges new `GraphEdge`s into `kb/graph.json`, updates `queue/inbox.jsonl` and `queue/ralph_state.json`.
  - Emits `VerificationScorecard` (both `.json` and `.md` summary).
  - Locally: commits to `curate/<YYYY-MM-DD>-<slug>` and opens a PR via `gh pr create` with the `VerificationScorecard` Markdown table in the PR body.
  - In GitHub Actions (`workflow_dispatch` / `schedule`): uses **`peter-evans/create-pull-request`** (`@v7`/`@v8`) with `permissions: { contents: write, pull-requests: write }` (leaving git commit/push to the action).
- **Direct Publish (`--publish`)**:
  - Permitted **only** when `VerificationScorecard.passed is True` (`quote_verified_rate == 1.0`, `hard_contradictions == 0`, `credibility_score >= min_publish_score`).
  - **Strictly forbidden** for MCP triggers.

---

### 3.2 Exact Pydantic v2 Schema Extensions

The following models extend `src/pqc_kb/schemas.py` (or a dedicated `src/pqc_kb/ralph/schemas.py` re-exported by `schemas.py`) while preserving full backward compatibility with existing `EntryFrontmatter`, `AtomicClaim`, `GraphEdge`, `QueueItem`, `RalphState`, and `OnDemandRunConfig`:

```python
from typing import Literal
from pydantic import BaseModel, Field

from pqc_kb.schemas import (
    AtomicClaim,
    CredibilityTier,
    EntryDomain,
    EntryFrontmatter,
    GraphEdge,
)

DeonticModality = Literal["OBLIGATION", "RECOMMENDATION", "PERMISSION", "DISCOURAGED", "PROHIBITION"]
StanceRelation = Literal["AGREE", "DIVERGE", "SILENT", "CONTRADICTION"]


class QuoteAnchor(BaseModel):
    """Deterministic location anchor inside a parsed source snapshot."""

    r2_key: str
    page: int | None = Field(default=None, ge=1)
    section_id: str | None = None
    char_start: int = Field(ge=0)
    char_end: int = Field(gt=0)
    alignment_score: float = Field(default=100.0, ge=0.0, le=100.0)


class JurisdictionalStance(BaseModel):
    """Authority, jurisdiction, and deontic scoping for a curated claim."""

    authority: str  # e.g., "NIST", "NSA-CNSA-2.0", "BSI", "ANSSI", "IETF", "RBI", "CERT-In"
    jurisdiction: str  # e.g., "US-CIVILIAN", "US-NSS", "DE", "FR", "EU", "IN", "GLOBAL"
    domain: EntryDomain
    applicability: str  # e.g., "TLS 1.3 key exchange", "National Security Systems"
    deontic_modality: DeonticModality
    effective_date: str | None = None  # ISO YYYY-MM-DD
    sunset_date: str | None = None  # ISO YYYY-MM-DD


class SupersessionProposal(BaseModel):
    """Proposed lineage update when a new source obsoletes or amends an existing entry."""

    target_entry_id: str
    proposed_by_entry_id: str
    relation: Literal["supersedes", "amends", "retracts"]
    rationale: str
    evidence_quote_span: str
    requires_human_approval: bool = True


class ExtractionResult(BaseModel):
    """Typed LLM extraction output enforced via `instructor` + Pydantic v2."""

    entry: EntryFrontmatter
    body_markdown: str
    claims: list[AtomicClaim] = Field(min_length=1)
    claim_anchors: dict[str, QuoteAnchor] = Field(default_factory=dict)
    stances: dict[str, JurisdictionalStance] = Field(default_factory=dict)
    graph_edges: list[GraphEdge] = Field(default_factory=list)
    supersession_proposals: list[SupersessionProposal] = Field(default_factory=list)
    credibility_bonuses: list[str] = Field(default_factory=list)
    credibility_penalties: list[str] = Field(default_factory=list)


class VerificationScorecard(BaseModel):
    """Fail-closed evaluation gate summary attached to every curation PR."""

    run_id: str
    queue_item_id: str
    entry_id: str
    as_of: str
    credibility_tier: CredibilityTier
    credibility_score: int = Field(ge=0, le=100)
    total_claims: int = Field(ge=0)
    verified_claims: int = Field(ge=0)
    unverified_claim_ids: list[str] = Field(default_factory=list)
    quote_verified_rate: float = Field(ge=0.0, le=1.0)
    hard_contradictions: int = Field(default=0, ge=0)
    jurisdictional_divergences: int = Field(default=0, ge=0)
    stance_relations: list[StanceRelation] = Field(default_factory=list)
    passed: bool
    failure_reasons: list[str] = Field(default_factory=list)
```

---

### 3.3 Integration with Existing Surfaces & Guardrails

| Existing Component | Integration Contract |
| :--- | :--- |
| **`pqc-kb run curate`** (`src/pqc_kb/cli.py`, `src/pqc_kb/ralph/curate.py`) | Retains `OnDemandRunConfig` (`--source`, `--url`, `--domain`, `--entry`, `--max-items`, `--dry-run`, `--publish`) and `CurateReport`. Adds `--llm-provider <auto\|ollama\|gemini\|groq\|openrouter\|none>` (where `none` preserves deterministic staging-only mode). |
| **`queue/.ralph.lock` & `queue/ralph_state.json`** (`src/pqc_kb/locking.py`, `RalphState`) | `RalphLock(root, mode="curate")` remains mandatory for all non-dry-run executions. `RalphState` records `processed_count`, `rejected_count`, and `last_run_at` atomically after each item. |
| **`LocalSnapshotStore` / `R2SnapshotStore`** (`src/pqc_kb/storage/r2.py`) | Stage 1 reads snapshots via `SnapshotStore` (`r2_key` / `sha256`). Verification never fetches live network URLs during Stage 4 — it verifies strictly against the immutable archived bytes. |
| **GitHub Actions (`workflow_dispatch`)** (`.github/workflows/`) | New `curate-pr.yml` workflow (`on: [workflow_dispatch, schedule]`) with `concurrency` group, `permissions: { contents: write, pull-requests: write }`, and `peter-evans/create-pull-request` (`@v7`/`@v8`) posting `VerificationScorecard` in the PR description. |
| **MCP Guardrails** | `trigger_curation` enforces: (1) per-tool cooldown window, (2) mandatory `--dry-run` preview before mutating invocation, and (3) `publish=False` hard-enforced (MCP callers can never push directly to `main`). |
| **Phase 5 macOS Desktop Control App** (Tauri v2) | Streams `pqc-kb run curate` stdout/stderr, renders `VerificationScorecard` pass/fail badges alongside `queue/.ralph.lock` status, and stores LLM provider keys (`GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`) in **macOS Keychain** — never plaintext `.env`. |

---

### 3.4 $0-Until-Scale LLM & Parsing Stack + Cost/Rate-Limit Guardrails

> **2026 Platform Deprecation Alert**: GitHub Models (`models.github.ai`) was officially retired on **July 30, 2026**. Do **not** implement or target a GitHub Models adapter.

| Priority | Provider / Adapter | Target Models (as of 2026-12-06) | Free-Tier Limits & Notes |
| :---: | :--- | :--- | :--- |
| **1 (Local)** | **Ollama** (`http://localhost:11434/v1` / `ollama` SDK) | `llama3.3`, `llama3.2`, `qwen2.5`, `mistral` | **$0**, zero rate limits, full data privacy; preferred for `launchd` local macOS runs. |
| **2 (Cloud)** | **Google AI Studio** (`google-genai` SDK) | `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemma-4` | No-credit-card free tier; project-level RPM/RPD limits. |
| **3 (Cloud)** | **Groq** (`groq` SDK) | `llama-3.1-8b-instant`, `llama-3.3-70b-versatile` | Fast LPU free tier (~30 RPM + daily token ceilings). |
| **4 (Fallback)** | **OpenRouter** (`https://openrouter.ai/api/v1` via `openai` SDK) | `:free` model variants | Capped at **20 RPM / 50 RPD** (1,000 RPD with $10+ all-time prepaid credits). |

**Cost & Rate-Limit Guardrails**:
1. **Zero-Token Pre-Filter**: `score_candidate()` runs before any LLM call; items below `min_publish_score` (`70`) without `auto_qualify` are routed to `queue/rejected.jsonl` at `$0` / `0` tokens.
2. **Resilience & Fallback Rotator**: Wrap provider calls with **`tenacity`** exponential backoff on HTTP `429` / transient errors, then rotate down the fallback chain (`Ollama -> Google AI Studio -> Groq -> OpenRouter :free`).
3. **Hard Run Caps**: Enforce `config.max_items <= 100` (default `10`), max `2` `instructor` validation retries per item, and a configurable per-run token/request ceiling (`max_llm_calls_per_run`, default `30`).
4. **No Heavy ML in Vercel/API**: `src/pqc_kb/api.py` remains free of LLM/parsing dependencies (`pymupdf4llm`, `instructor`, `rapidfuzz` are isolated to `src/pqc_kb/ralph/` and optional `curate` extras in `pyproject.toml`).

---

## 4. Phased Implementation Plan (Phase 3B: Autonomous Curation Engine)

Each sub-phase below includes exact module boundaries, verification commands, eval gates, and **Flash vs. Pro** model suitability markers per workspace quota discipline.

### Phase 3B.1 — Schema Extensions & Anchor-Preserving Parsers
- **Scope**:
  - Add `QuoteAnchor`, `JurisdictionalStance`, `SupersessionProposal`, `ExtractionResult`, and `VerificationScorecard` to `src/pqc_kb/schemas.py` (or `src/pqc_kb/ralph/schemas.py` re-exported from `schemas.py`).
  - Create `src/pqc_kb/ralph/parsers.py` implementing `parse_snapshot(data: bytes, doc_type: DocType, r2_key: str) -> ParsedDocument` using `pymupdf4llm` (`page_chunks=True`) -> `pypdf` -> `markitdown` for PDFs, `beautifulsoup4` (`[id^=section-]`) for RFC HTML, and `trafilatura` for general HTML.
  - Add unit tests in `tests/test_parsers.py` and `tests/test_schemas.py`.
- **Model Marker**: **Good Flash task** (well-specified Pydantic models + deterministic parser wrappers + fixture tests).

### Phase 3B.2 — $0 LLM Adapter Layer & Structured Extractor
- **Scope**:
  - Create `src/pqc_kb/ralph/llm.py` implementing `LLMClientProtocol`, provider rotator (`Ollama`, `google-genai`, `groq`, `openrouter`), `tenacity` 429 backoff, and per-run call budget enforcement.
  - Create `src/pqc_kb/ralph/extractor.py` using `instructor` + Pydantic v2 `ExtractionResult` with max `2` self-correction retries.
  - Add mocked provider/retry tests in `tests/test_llm_extractor.py` (zero live network calls in CI).
- **Model Marker**: **Pro task** (protocol design, `instructor` retry semantics, and strict `basedpyright` typing across optional SDKs).

### Phase 3B.3 — Fail-Closed `rapidfuzz` Alignment & 2-Layer Divergence Gate
- **Scope**:
  - Extend `src/pqc_kb/verify/grounding.py` with `verify_quote_span_aligned()` using `rapidfuzz.fuzz.partial_ratio_alignment`, enforcing raw-offset mapping, `> 64`-char LCS boundary trimming, and `score >= 95.0` fail-closed gating.
  - Create `src/pqc_kb/verify/divergence.py` implementing 2-layer `classify_stance_divergence(claims, stances)` (`AGREE`, `DIVERGE`, `SILENT`, `CONTRADICTION`) and `build_verification_scorecard()`.
  - Add adversarial fixtures in `tests/test_grounding.py` and `tests/test_divergence.py` (including NIST pure/transitional vs. BSI/ANSSI hybrid vs. NSA CNSA 2.0 pure PQC).
- **Model Marker**: **Pro task** (subtle `rapidfuzz` offset/LCS edge cases and deontic/jurisdictional logic).

### Phase 3B.4 — Ralph Loop Runner, PR Automation & Workflow Integration
- **Scope**:
  - Upgrade `src/pqc_kb/ralph/curate.py` (`run_curate`) to execute Stages 1–5 per `QueueItem` under `RalphLock`, emitting `VerificationScorecard` JSON/Markdown and `kb/` updates in branch mode.
  - Wire `--llm-provider` into `src/pqc_kb/cli.py` and update `pyproject.toml` optional `[curate]` dependency group (`pymupdf4llm`, `pypdf`, `markitdown`, `beautifulsoup4`, `trafilatura`, `instructor`, `rapidfuzz`, `tenacity`, `google-genai`, `groq`, `openai`, `ollama`).
  - Add `.github/workflows/curate-pr.yml` using `peter-evans/create-pull-request` (`@v7`/`@v8`) on `workflow_dispatch` + weekly `schedule`.
- **Model Marker**: **Good Flash task** (wiring existing runner, CLI flags, `pyproject.toml` extras, and GH Actions YAML).

### Phase 3B.5 — Verification Gate & Curation Eval Gate
Every Phase 3B PR must pass the full repository verification gate **plus** the Phase 3B curation eval suite:

```bash
# Core repo verification gate
uv run pytest && uv run ruff check . && uv run basedpyright && uv run pqc-kb validate

# Phase 3B Curation & Grounding Eval Gate (to be added in tests/evals/test_curation_grounding.py)
uv run pytest tests/evals/test_curation_grounding.py -v
```

**Mandatory Eval Gate Thresholds**:
1. **Quote Grounding Precision = `1.00`**: Zero fabricated or unaligned `quote_span`s may ever receive `quote_verified = True` (tested against mutated/paraphrased negative fixtures).
2. **Jurisdictional Divergence False-Positive Rate = `0.00`**: NIST IR 8547 vs. BSI TR-02102-1 vs. ANSSI vs. NSA CNSA 2.0 fixture pairs must classify as `DIVERGE`, never `CONTRADICTION`.
3. **Hard Contradiction Recall = `1.00`**: Conflicting claims within the *same* `(jurisdiction, applicability, timeline)` must emit `CONTRADICTION` and set `VerificationScorecard.passed = False`.
4. **Fail-Closed Gate**: Any run with `quote_verified_rate < 1.0` or `hard_contradictions > 0` must block `--publish` and set `VerificationScorecard.passed = False`.
