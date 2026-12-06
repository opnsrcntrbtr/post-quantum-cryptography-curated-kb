# AGENTS.md — Post-Quantum Cryptography Curated Knowledge Base

This repository (`post-quantum-cryptography-curated-kb`) is the canonical source of truth for a curated, provenance-backed Post-Quantum Cryptography (PQC) knowledge base.

## 1. Repository Layout

```text
.
├── .agents/rules/project.md   # Antigravity workspace rule pointing here
├── config/
│   ├── credibility.yaml       # T1–T4 credibility rubric, bonuses, penalties, min_publish_score
│   └── retrieval.yaml         # Embedding model, RRF k, tier weights, abstain threshold
├── docs/
│   └── ARCHITECTURE.md        # Complete system architecture & 5-phase roadmap
├── kb/
│   ├── entries/<domain>/<slug>.md  # Curated KB entries (YAML frontmatter + Markdown)
│   ├── claims.jsonl           # Atomic claims with verbatim quote_span & provenance
│   └── graph.json             # Lineage & dependency graph edges
├── queue/
│   ├── inbox.jsonl            # Discovered candidate items awaiting curation
│   └── ralph_state.json       # Persistent Ralph loop state & active lock metadata
├── sources/
│   └── registry.yaml          # Authoritative source registry (T1–T4)
├── src/pqc_kb/                # Python 3.12+ package (schemas, credibility, loader, cli)
├── tests/                     # Pytest suite (schemas, credibility, kb integrity, cli)
├── pyproject.toml             # uv / hatchling project manifest, ruff & basedpyright config
└── README.md                  # Overview & quickstart
```

## 2. Python & Tooling Conventions

- **Runtime**: Python `>=3.12` (pinned via `.python-version`), managed with `uv` + `.venv`.
- **Typing & Linting**: `basedpyright` in strict mode and `ruff` must pass with zero errors.
- **Validation**: All YAML/JSON/Markdown boundary models use Pydantic v2 (`src/pqc_kb/schemas.py`).
- **Verification Gate** (run after every change before claiming done):
  ```bash
  uv run pytest && uv run ruff check . && uv run basedpyright && uv run pqc-kb validate
  ```

## 3. Provenance & Fail-Closed Integrity Rules

1. **Never invent hashes or verification flags**: Do not fabricate `sha256` digests, `r2_key` paths, or `fetched_at` timestamps. Until a source is fetched and archived in Cloudflare R2, set `sha256: null`, `snapshot_status: "pending"`, `r2_key: null`, and `quote_verified: false`.
2. **Fail-closed `quote_span`**: Every `AtomicClaim` in `kb/claims.jsonl` must include a verbatim `quote_span`. In automated curation/audit, `quote_verified` may only be set to `true` after deterministic substring/fuzzy matching against the archived R2 snapshot.
3. **Config & registry versioning**: Every config (`config/*.yaml`, `sources/registry.yaml`, `kb/graph.json`) carries `as_of` and `source` metadata. Never hardcode rubric weights or source URLs inside Python modules.

## 4. Mutation, Concurrency & Safety Rules

- **Branch/PR-first**: On-demand `curate` and `audit` runs must commit to a feature branch / PR unless `--publish` is explicitly passed.
- **Concurrency locks**: Respect `queue/.ralph.lock` locally and GitHub Actions `concurrency` groups in CI so two mutating runs never race on `kb/` or `queue/`.
- **Secrets**: Never read, log, or commit `.env` files, API tokens, or R2/HF credentials. Local desktop automation (Phase 5) stores secrets in macOS Keychain, never plaintext `.env`.
- **Git discipline**: Check `git status` before editing. Never push, force-push, rebase shared branches, or merge without explicit user approval.
