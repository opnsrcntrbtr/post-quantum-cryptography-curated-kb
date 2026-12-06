"""Apply verified synthesis extractions to the curated PQC knowledge base."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel

from pqc_kb.loader import load_claims, load_graph
from pqc_kb.ralph.synthesize import render_pr_markdown
from pqc_kb.schemas import (
    AtomicClaim,
    ExtractionResult,
    GraphDocument,
    GraphEdge,
    VerificationScorecard,
)
from pqc_kb.verify.manifest import write_kb_manifest


class ApplyResult(BaseModel):
    """Structured result of applying (or rejecting/previewing) an extraction."""

    entry_id: str
    entry_path: str
    claims_added: int
    edges_added: int
    manifest_root_sha256: str | None = None
    scorecard_passed: bool
    pr_markdown: str
    dry_run: bool


def _render_entry_markdown(extraction: ExtractionResult) -> str:
    """Render an EntryFrontmatter + Markdown body into a KB entry document."""
    frontmatter_yaml = yaml.safe_dump(  # pyright: ignore[reportUnknownMemberType]
        extraction.entry.model_dump(mode="json"),
        sort_keys=False,
        allow_unicode=True,
    ).rstrip("\n")
    body = extraction.body_markdown.lstrip("\n").rstrip("\n")
    if body:
        return f"---\n{frontmatter_yaml}\n---\n\n{body}\n"
    return f"---\n{frontmatter_yaml}\n---\n"


def _append_deduped_claims(claims_path: Path, new_claims: list[AtomicClaim]) -> int:
    """Append claims with unseen `claim_id`s to `kb/claims.jsonl`."""
    existing_claims: list[AtomicClaim] = []
    if claims_path.is_file():
        existing_claims = load_claims(claims_path)

    seen_ids: set[str] = {claim.claim_id for claim in existing_claims}
    to_append: list[AtomicClaim] = []
    for claim in new_claims:
        if claim.claim_id in seen_ids:
            continue
        seen_ids.add(claim.claim_id)
        to_append.append(claim)

    if not to_append:
        if not claims_path.exists():
            claims_path.parent.mkdir(parents=True, exist_ok=True)
            claims_path.write_text("", encoding="utf-8")
        return 0

    claims_path.parent.mkdir(parents=True, exist_ok=True)
    needs_leading_newline = False
    if claims_path.is_file():
        raw = claims_path.read_text(encoding="utf-8")
        if raw and not raw.endswith("\n"):
            needs_leading_newline = True

    lines = "".join(f"{claim.model_dump_json()}\n" for claim in to_append)
    with claims_path.open("a", encoding="utf-8") as handle:
        if needs_leading_newline:
            handle.write("\n")
        handle.write(lines)

    return len(to_append)


def _merge_deduped_edges(
    graph_path: Path,
    new_edges: list[GraphEdge],
    as_of: str,
) -> int:
    """Merge unseen `(source, target, relation, entry_id)` edges into `kb/graph.json`."""
    if graph_path.is_file():
        graph_doc = load_graph(graph_path)
    else:
        graph_doc = GraphDocument(as_of=as_of, edges=[])

    seen_keys: set[tuple[str, str, str, str]] = {
        (edge.source, edge.target, edge.relation, edge.entry_id) for edge in graph_doc.edges
    }
    added_edges: list[GraphEdge] = []
    for edge in new_edges:
        key = (edge.source, edge.target, edge.relation, edge.entry_id)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        added_edges.append(edge)

    if added_edges or not graph_path.exists():
        updated_graph = GraphDocument(
            as_of=as_of if added_edges else graph_doc.as_of,
            edges=[*graph_doc.edges, *added_edges],
        )
        graph_path.parent.mkdir(parents=True, exist_ok=True)
        graph_path.write_text(updated_graph.model_dump_json(indent=2) + "\n", encoding="utf-8")

    return len(added_edges)


def apply_extraction_to_kb(
    root: Path,
    extraction: ExtractionResult,
    scorecard: VerificationScorecard,
    *,
    dry_run: bool = False,
) -> ApplyResult:
    """Apply a verified ExtractionResult to `kb/` (fail-closed if scorecard failed)."""
    rel_entry_path = (
        Path("kb") / "entries" / extraction.entry.domain / f"{extraction.entry.id}.md"
    ).as_posix()
    pr_markdown = render_pr_markdown(extraction, scorecard)

    if not scorecard.passed:
        return ApplyResult(
            entry_id=extraction.entry.id,
            entry_path=rel_entry_path,
            claims_added=0,
            edges_added=0,
            manifest_root_sha256=None,
            scorecard_passed=False,
            pr_markdown=pr_markdown,
            dry_run=dry_run,
        )

    if dry_run:
        return ApplyResult(
            entry_id=extraction.entry.id,
            entry_path=rel_entry_path,
            claims_added=0,
            edges_added=0,
            manifest_root_sha256=None,
            scorecard_passed=True,
            pr_markdown=pr_markdown,
            dry_run=True,
        )

    entry_file = root / rel_entry_path
    entry_file.parent.mkdir(parents=True, exist_ok=True)
    entry_file.write_text(_render_entry_markdown(extraction), encoding="utf-8")

    claims_added = _append_deduped_claims(root / "kb" / "claims.jsonl", extraction.claims)
    edges_added = _merge_deduped_edges(
        root / "kb" / "graph.json",
        extraction.edges,
        as_of=extraction.entry.as_of,
    )
    manifest = write_kb_manifest(root)

    return ApplyResult(
        entry_id=extraction.entry.id,
        entry_path=rel_entry_path,
        claims_added=claims_added,
        edges_added=edges_added,
        manifest_root_sha256=manifest.root_sha256,
        scorecard_passed=True,
        pr_markdown=pr_markdown,
        dry_run=False,
    )
