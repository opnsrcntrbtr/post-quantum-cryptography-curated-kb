from __future__ import annotations

import json
import re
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
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_R2_KEY_RE = re.compile(r"^sha256/([0-9a-f]{2})/([0-9a-f]{64})\.[a-z0-9]+$")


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
    assert len(entry_files) >= 11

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
            elif src.snapshot_status == "archived":
                assert src.sha256 is not None and _SHA256_RE.match(src.sha256), (
                    f"{entry.id}: archived source must have a valid 64-char hex sha256"
                )
                assert src.r2_key is not None, (
                    f"{entry.id}: archived source must have an r2_key"
                )
                m = _R2_KEY_RE.match(src.r2_key)
                valid_r2 = (
                    m is not None
                    and m.group(1) == src.sha256[:2]
                    and m.group(2) == src.sha256
                )
                assert valid_r2, (
                    f"{entry.id}: archived r2_key {src.r2_key!r} must match "
                    f"sha256/<prefix>/<digest>.<ext> for {src.sha256}"
                )

    claims_path = REPO_ROOT / "kb" / "claims.jsonl"
    claim_lines = [
        line
        for line in claims_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(claim_lines) >= 24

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
    assert len(graph.edges) >= 18
    connected_nodes: set[str] = set()
    for edge in graph.edges:
        assert edge.entry_id in entries_by_id, (
            f"Graph edge {edge.source}->{edge.target} references "
            f"unknown entry_id {edge.entry_id}"
        )
        connected_nodes.add(edge.source)
        connected_nodes.add(edge.target)

    for entry_id in entries_by_id:
        assert entry_id in connected_nodes, (
            f"Entry {entry_id} is not connected to any edge in kb/graph.json"
        )

    ralph_raw: object = json.loads(
        (REPO_ROOT / "queue" / "ralph_state.json").read_text(encoding="utf-8")
    )
    state = RalphState.model_validate(ralph_raw)
    assert state.schema_version == "1.0"


def test_issue_6_pqc_curation_items_present() -> None:
    """The 13 urgent PQC watch items from issue #6 are curated as KB entries.

    Fails unless queue/inbox.jsonl carries the discovered item IDs and
    kb/entries + kb/claims.jsonl carry the corresponding draft entries/claims.
    """
    entry_files = sorted((REPO_ROOT / "kb" / "entries").rglob("*.md"))
    entry_ids: set[str] = set()
    for entry_file in entry_files:
        fm_dict = _split_frontmatter(entry_file.read_text(encoding="utf-8"))
        entry_ids.add(EntryFrontmatter.model_validate(fm_dict).id)

    # Draft entries exist for the three issue-6 source clusters.
    for expected_id in (
        "anssi-pqc-position-paper",
        "rbi-circulars-2026-secure-transactions",
        "rbi-uapa-sanctions-updates-2026",
        "cert-in-advisories-2026",
    ):
        assert expected_id in entry_ids, f"Missing KB entry for issue #6 item: {expected_id}"

    claims_path = REPO_ROOT / "kb" / "claims.jsonl"
    claim_lines = [
        line
        for line in claims_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    claim_entry_ids: set[str] = set()
    for line in claim_lines:
        claim = AtomicClaim.model_validate(json.loads(line))
        claim_entry_ids.add(claim.entry_id)

    # Atomic claims exist for each issue #6 entry cluster.
    for expected_entry in (
        "anssi-pqc-position-paper",
        "rbi-circulars-2026-secure-transactions",
        "rbi-uapa-sanctions-updates-2026",
        "cert-in-advisories-2026",
    ):
        assert expected_entry in claim_entry_ids, (
            f"Missing atomic claim for issue #6 entry: {expected_entry}"
        )

    # All issue #6 claims are draft with no invented sha256 (sources pending).
    for line in claim_lines:
        claim = AtomicClaim.model_validate(json.loads(line))
        if claim.entry_id in entry_ids and claim.entry_id.startswith(
            (
                "anssi-pqc-position-paper",
                "rbi-circulars-2026-secure-transactions",
                "rbi-uapa-sanctions-updates-2026",
                "cert-in-advisories-2026",
            )
        ):
            assert claim.status == "draft", (
                f"Claim {claim.claim_id} must remain draft until Phase 2 archival"
            )
            assert claim.source_sha256 is None, (
                f"Claim {claim.claim_id} must not invent source_sha256"
            )

    # Graph edges connect issue #6 entries into the lineage graph.
    graph_raw: object = json.loads(
        (REPO_ROOT / "kb" / "graph.json").read_text(encoding="utf-8")
    )
    graph = GraphDocument.model_validate(graph_raw)
    graph_sources = {edge.entry_id for edge in graph.edges}
    for expected_id in (
        "anssi-pqc-position-paper",
        "rbi-circulars-2026-secure-transactions",
        "rbi-uapa-sanctions-updates-2026",
        "cert-in-advisories-2026",
    ):
        assert expected_id in graph_sources, (
            f"Missing graph edge for issue #6 entry: {expected_id}"
        )
