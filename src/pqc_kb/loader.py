"""Loaders and repository integrity validator for the PQC knowledge base."""

from pathlib import Path
from typing import cast

import yaml
from pydantic import BaseModel, Field, ValidationError

from pqc_kb.credibility import load_credibility_config
from pqc_kb.schemas import (
    AtomicClaim,
    EntryFrontmatter,
    GraphDocument,
    RalphState,
    RetrievalConfig,
    SourceRegistry,
)


class ParsedEntry(BaseModel):
    """Parsed KB markdown entry with validated frontmatter and body text."""

    frontmatter: EntryFrontmatter
    body: str
    path: Path


class ValidationReport(BaseModel):
    """Summary of repository schema and cross-reference validation."""

    ok: bool
    entries_count: int = 0
    claims_count: int = 0
    edges_count: int = 0
    sources_count: int = 0
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def split_frontmatter(text: str, path: Path | None = None) -> tuple[dict[str, object], str]:
    """Split strict YAML frontmatter (`---` delimited) from a markdown document."""
    location = str(path) if path is not None else "<string>"
    normalized = text.replace("\r\n", "\n")

    if not normalized.startswith("---\n"):
        raise ValueError(f"{location}: missing opening '---' YAML frontmatter delimiter")

    rest = normalized[4:]
    closing_idx = rest.find("\n---")
    if closing_idx == -1:
        raise ValueError(f"{location}: missing closing '---' YAML frontmatter delimiter")

    yaml_block = rest[:closing_idx]
    after_fence = rest[closing_idx + 4 :]

    if after_fence and not after_fence.startswith("\n"):
        raise ValueError(f"{location}: invalid closing '---' frontmatter fence")

    body = after_fence.lstrip("\n")
    parsed: object = yaml.safe_load(yaml_block)
    if not isinstance(parsed, dict):
        raise ValueError(f"{location}: YAML frontmatter must be a mapping")

    return cast(dict[str, object], parsed), body


def load_entry(path: Path) -> ParsedEntry:
    """Load and validate a single markdown KB entry."""
    text = path.read_text(encoding="utf-8")
    raw_meta, body = split_frontmatter(text, path=path)
    frontmatter = EntryFrontmatter.model_validate(raw_meta)
    return ParsedEntry(frontmatter=frontmatter, body=body, path=path)


def load_entries(entries_dir: Path) -> list[ParsedEntry]:
    """Load all markdown entries recursively under `kb/entries/`."""
    if not entries_dir.exists():
        return []
    return [load_entry(path) for path in sorted(entries_dir.rglob("*.md"))]


def load_claims(claims_path: Path) -> list[AtomicClaim]:
    """Load and validate atomic claims from `kb/claims.jsonl`."""
    claims: list[AtomicClaim] = []
    for line_no, raw_line in enumerate(
        claims_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        stripped = raw_line.strip()
        if not stripped:
            continue
        try:
            claims.append(AtomicClaim.model_validate_json(stripped))
        except ValidationError as exc:
            raise ValueError(f"{claims_path}:{line_no}: {exc}") from exc
    return claims


def load_graph(graph_path: Path) -> GraphDocument:
    """Load and validate `kb/graph.json`."""
    return GraphDocument.model_validate_json(graph_path.read_text(encoding="utf-8"))


def load_source_registry(registry_path: Path) -> SourceRegistry:
    """Load and validate `sources/registry.yaml`."""
    raw: object = yaml.safe_load(registry_path.read_text(encoding="utf-8"))
    return SourceRegistry.model_validate(raw)


def load_retrieval_config(config_path: Path) -> RetrievalConfig:
    """Load and validate `config/retrieval.yaml`."""
    raw: object = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    return RetrievalConfig.model_validate(raw)


def load_ralph_state(state_path: Path) -> RalphState:
    """Load and validate `queue/ralph_state.json`."""
    return RalphState.model_validate_json(state_path.read_text(encoding="utf-8"))


def validate_repo(root: Path) -> ValidationReport:
    """Validate all configs, registry, KB entries, claims, graph, and cross-references."""
    errors: list[str] = []
    warnings: list[str] = []

    credibility_path = root / "config" / "credibility.yaml"
    if credibility_path.exists():
        try:
            _ = load_credibility_config(credibility_path)
        except (OSError, ValidationError, yaml.YAMLError, ValueError) as exc:
            errors.append(f"config/credibility.yaml: {exc}")
    else:
        errors.append("Missing config/credibility.yaml")

    retrieval_path = root / "config" / "retrieval.yaml"
    if retrieval_path.exists():
        try:
            _ = load_retrieval_config(retrieval_path)
        except (OSError, ValidationError, yaml.YAMLError, ValueError) as exc:
            errors.append(f"config/retrieval.yaml: {exc}")
    else:
        errors.append("Missing config/retrieval.yaml")

    sources_count = 0
    registry_path = root / "sources" / "registry.yaml"
    if registry_path.exists():
        try:
            registry = load_source_registry(registry_path)
            sources_count = len(registry.sources)
        except (OSError, ValidationError, yaml.YAMLError, ValueError) as exc:
            errors.append(f"sources/registry.yaml: {exc}")
    else:
        errors.append("Missing sources/registry.yaml")

    state_path = root / "queue" / "ralph_state.json"
    if state_path.exists():
        try:
            _ = load_ralph_state(state_path)
        except (OSError, ValidationError, ValueError) as exc:
            errors.append(f"queue/ralph_state.json: {exc}")
    else:
        errors.append("Missing queue/ralph_state.json")

    entry_ids: set[str] = set()
    entries_dir = root / "kb" / "entries"
    entries_count = 0
    if entries_dir.exists():
        for entry_path in sorted(entries_dir.rglob("*.md")):
            try:
                parsed = load_entry(entry_path)
            except (OSError, ValidationError, yaml.YAMLError, ValueError) as exc:
                errors.append(f"{entry_path.relative_to(root)}: {exc}")
                continue
            entries_count += 1
            entry_id = parsed.frontmatter.id
            if entry_id in entry_ids:
                errors.append(f"Duplicate entry id '{entry_id}' in {entry_path.relative_to(root)}")
            entry_ids.add(entry_id)
    else:
        errors.append("Missing kb/entries directory")

    claims_count = 0
    claims_path = root / "kb" / "claims.jsonl"
    if claims_path.exists():
        try:
            claims = load_claims(claims_path)
            claims_count = len(claims)
            seen_claim_ids: set[str] = set()
            for claim in claims:
                if claim.claim_id in seen_claim_ids:
                    errors.append(f"Duplicate claim_id '{claim.claim_id}' in kb/claims.jsonl")
                seen_claim_ids.add(claim.claim_id)
                if claim.entry_id not in entry_ids:
                    errors.append(
                        f"Claim '{claim.claim_id}' references unknown entry_id '{claim.entry_id}'"
                    )
                if claim.quote_verified and claim.source_sha256 is None:
                    errors.append(
                        f"Claim '{claim.claim_id}' has quote_verified=True without source_sha256"
                    )
        except (OSError, ValueError) as exc:
            errors.append(f"kb/claims.jsonl: {exc}")
    else:
        errors.append("Missing kb/claims.jsonl")

    edges_count = 0
    graph_path = root / "kb" / "graph.json"
    if graph_path.exists():
        try:
            graph = load_graph(graph_path)
            edges_count = len(graph.edges)
            for idx, edge in enumerate(graph.edges):
                if edge.entry_id not in entry_ids:
                    errors.append(
                        f"Graph edge #{idx} ({edge.source} -> {edge.target}) "
                        f"references unknown entry_id '{edge.entry_id}'"
                    )
        except (OSError, ValidationError, ValueError) as exc:
            errors.append(f"kb/graph.json: {exc}")
    else:
        errors.append("Missing kb/graph.json")

    if entries_count == 0 and not errors:
        warnings.append("No KB entries found under kb/entries/")

    return ValidationReport(
        ok=len(errors) == 0,
        entries_count=entries_count,
        claims_count=claims_count,
        edges_count=edges_count,
        sources_count=sources_count,
        errors=errors,
        warnings=warnings,
    )
