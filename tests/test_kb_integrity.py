from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import yaml

from pqc_kb.loader import validate_repo
from pqc_kb.schemas import (
    AtomicClaim,
    CredibilityConfig,
    EntryFrontmatter,
    GraphDocument,
    RalphState,
    RetrievalConfig,
    SourceRegistry,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def _split_frontmatter(markdown_text: str) -> dict[str, object]:
    lines = markdown_text.splitlines()
    assert lines and lines[0].strip() == "---", "Missing opening YAML frontmatter fence"
    end_idx = next(
        (idx for idx, line in enumerate(lines[1:], start=1) if line.strip() == "---"),
        None,
    )
    assert end_idx is not None, "Missing closing YAML frontmatter fence"
    raw_yaml = "\n".join(lines[1:end_idx])
    parsed: object = yaml.safe_load(raw_yaml)
    assert isinstance(parsed, dict)
    typed_dict = cast(dict[object, object], parsed)
    return {str(k): v for k, v in typed_dict.items()}


def test_validate_repo_passes() -> None:
    report = validate_repo(REPO_ROOT)
    assert report.ok is True
    assert report.errors == []


def test_configs_and_registry_parse_cleanly() -> None:
    cred_raw: object = yaml.safe_load(
        (REPO_ROOT / "config" / "credibility.yaml").read_text(encoding="utf-8")
    )
    cred_cfg = CredibilityConfig.model_validate(cred_raw)
    assert cred_cfg.min_publish_score == 70

    ret_raw: object = yaml.safe_load(
        (REPO_ROOT / "config" / "retrieval.yaml").read_text(encoding="utf-8")
    )
    ret_cfg = RetrievalConfig.model_validate(ret_raw)
    assert ret_cfg.embedding_dim == 384

    reg_raw: object = yaml.safe_load(
        (REPO_ROOT / "sources" / "registry.yaml").read_text(encoding="utf-8")
    )
    registry = SourceRegistry.model_validate(reg_raw)
    assert len(registry.sources) >= 15


def test_seed_entries_claims_graph_and_state_integrity() -> None:
    entry_files = sorted((REPO_ROOT / "kb" / "entries").rglob("*.md"))
    assert len(entry_files) >= 5

    entries_by_id: dict[str, EntryFrontmatter] = {}
    for entry_file in entry_files:
        fm_dict = _split_frontmatter(entry_file.read_text(encoding="utf-8"))
        entry = EntryFrontmatter.model_validate(fm_dict)
        entries_by_id[entry.id] = entry

        for src in entry.sources:
            if src.snapshot_status == "pending":
                assert src.sha256 is None, (
                    f"{entry.id}: pending source must not have invented sha256"
                )
                assert src.r2_key is None, (
                    f"{entry.id}: pending source must not have invented r2_key"
                )

    claims_path = REPO_ROOT / "kb" / "claims.jsonl"
    claim_lines = [
        line
        for line in claims_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(claim_lines) >= 10

    for line in claim_lines:
        claim = AtomicClaim.model_validate(json.loads(line))
        assert claim.entry_id in entries_by_id, (
            f"Claim {claim.claim_id} references unknown entry_id {claim.entry_id}"
        )
        parent_entry = entries_by_id[claim.entry_id]
        if all(src.snapshot_status == "pending" for src in parent_entry.sources):
            assert claim.quote_verified is False, (
                f"Claim {claim.claim_id} cannot be quote_verified=True "
                "while parent sources are pending"
            )
            assert claim.source_sha256 is None, (
                f"Claim {claim.claim_id} must not have invented source_sha256"
            )

    graph_raw: object = json.loads(
        (REPO_ROOT / "kb" / "graph.json").read_text(encoding="utf-8")
    )
    graph = GraphDocument.model_validate(graph_raw)
    assert len(graph.edges) >= 1
    for edge in graph.edges:
        assert edge.entry_id in entries_by_id, (
            f"Graph edge {edge.source}->{edge.target} references "
            f"unknown entry_id {edge.entry_id}"
        )

    ralph_raw: object = json.loads(
        (REPO_ROOT / "queue" / "ralph_state.json").read_text(encoding="utf-8")
    )
    state = RalphState.model_validate(ralph_raw)
    assert state.schema_version == "1.0"
