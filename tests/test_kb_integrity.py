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


def test_issue_11_new_entries_exist() -> None:
    """Verify the 13 watch-detected PQC items from issue #11 are present.

    This test fails without the issue #11 curation change because none of
    these entry IDs existed on main before the PR.
    """
    entry_files = sorted((REPO_ROOT / "kb" / "entries").rglob("*.md"))
    entry_ids: set[str] = set()
    for entry_file in entry_files:
        fm_dict = _split_frontmatter(entry_file.read_text(encoding="utf-8"))
        entry = EntryFrontmatter.model_validate(fm_dict)
        entry_ids.add(entry.id)

    expected_entry_ids = {
        "anssi-pqc-position-paper",
        "cert-in-pqc-advisories-tracking",
        "rbi-branch-authorisation-circulars-2026",
        "rbi-fcnr-b-swap-facility-2026",
        "rbi-rural-coop-concentration-risk-repeal-2026",
        "rbi-rural-coop-credit-facilities-amendment-2026",
    }
    missing = expected_entry_ids - entry_ids
    assert not missing, f"Missing issue #11 entry IDs: {sorted(missing)}"

    # All new entries must be draft/T1 with pending snapshot status
    for entry_file in entry_files:
        fm_dict = _split_frontmatter(entry_file.read_text(encoding="utf-8"))
        entry = EntryFrontmatter.model_validate(fm_dict)
        if entry.id in expected_entry_ids:
            assert entry.status == "draft", f"{entry.id}: expected draft status"
            assert entry.credibility_tier == "T1", f"{entry.id}: expected T1 tier"
            for src in entry.sources:
                assert src.snapshot_status == "pending", (
                    f"{entry.id}: expected pending snapshot status"
                )
                assert src.sha256 is None, (
                    f"{entry.id}: pending source must not have invented sha256"
                )
                assert src.r2_key is None, (
                    f"{entry.id}: pending source must not have invented r2_key"
                )


def test_issue_11_claims_reference_new_entries() -> None:
    """Verify AtomicClaim records exist for the new issue #11 entries."""
    claims_path = REPO_ROOT / "kb" / "claims.jsonl"
    claim_lines = [
        line
        for line in claims_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    claim_entry_ids = {
        json.loads(line)["entry_id"] for line in claim_lines
    }
    expected_entry_ids = {
        "anssi-pqc-position-paper",
        "cert-in-pqc-advisories-tracking",
        "rbi-branch-authorisation-circulars-2026",
        "rbi-fcnr-b-swap-facility-2026",
        "rbi-rural-coop-concentration-risk-repeal-2026",
        "rbi-rural-coop-credit-facilities-amendment-2026",
    }
    missing = expected_entry_ids - claim_entry_ids
    assert not missing, f"Missing claims for entry IDs: {sorted(missing)}"


def test_issue_11_graph_edges_reference_new_entries() -> None:
    """Verify graph edges exist for the new issue #11 entries."""
    graph_raw: object = json.loads(
        (REPO_ROOT / "kb" / "graph.json").read_text(encoding="utf-8")
    )
    graph = GraphDocument.model_validate(graph_raw)
    graph_edge_entry_ids = {edge.entry_id for edge in graph.edges}
    expected_entry_ids = {
        "anssi-pqc-position-paper",
        "cert-in-pqc-advisories-tracking",
        "rbi-branch-authorisation-circulars-2026",
        "rbi-fcnr-b-swap-facility-2026",
        "rbi-rural-coop-concentration-risk-repeal-2026",
        "rbi-rural-coop-credit-facilities-amendment-2026",
    }
    missing = expected_entry_ids - graph_edge_entry_ids
    assert not missing, f"Missing graph edges for entry IDs: {sorted(missing)}"


def test_issue_11_queue_items_exist() -> None:
    """Verify all 13 watch-detected queue items are in the inbox."""
    inbox_lines = [
        line
        for line in (REPO_ROOT / "queue" / "inbox.jsonl").read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    ]
    assert len(inbox_lines) == 13, (
        f"Expected 13 queue items for issue #11, got {len(inbox_lines)}"
    )
    queue_ids = {json.loads(line)["id"] for line in inbox_lines}
    expected_queue_ids = {
        "nsa-cnsa-2-0:8f1ec1d98b62",
        "anssi-pqc:c60fb7b2efd4",
        "cert-in-advisories:056383dd1ceb",
        "rbi-circulars:ca4ae0cedb0d",
        "rbi-circulars:ff73302e0994",
        "rbi-circulars:56b6cdf25e5e",
        "rbi-circulars:d3d9a663d938",
        "rbi-circulars:4c49bd7713d4",
        "rbi-circulars:901a903f22fd",
        "rbi-circulars:ff50a2637c76",
        "rbi-circulars:c0c2336cfe13",
        "rbi-circulars:77eeb7bcd94e",
        "rbi-circulars:ddb94555a4e9",
    }
    missing = expected_queue_ids - queue_ids
    assert not missing, f"Missing queue item IDs: {sorted(missing)}"
