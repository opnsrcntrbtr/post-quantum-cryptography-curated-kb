# Post-Quantum Cryptography Curated Knowledge Base (`pqc-kb`)

A provenance-backed, fail-closed knowledge base for Post-Quantum Cryptography covering standards, algorithms, implementations, vulnerabilities, compliance, and migration.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the complete system specification, credibility rubric, hybrid Ralph loop design, $0-until-scale storage architecture, and 5-phase roadmap.

## Quickstart

Requires Python `3.12+` and [`uv`](https://docs.astral.sh/uv/).

```bash
# Validate repository integrity (configs, registry, KB entries, claims, graph)
uv run pqc-kb validate

# Inspect repository summary
uv run pqc-kb info

# Preview an on-demand watch run (dry-run)
uv run pqc-kb run watch --dry-run --source nist-csrc --max-items 5
```

## Verification Gate

```bash
uv run pytest && uv run ruff check . && uv run basedpyright && uv run pqc-kb validate
```
