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


def test_issue_11_pqc_curation_items_present() -> None:
    """Issue #11 requires curating exactly 13 PQC watch items.

    Each item must appear as an AtomicClaim in kb/claims.jsonl whose source_url
    matches the issue's watch URL, and each corresponding entry markdown must
    carry the issue's source ID marker (e.g. rbi-circulars:ca4ae0cedb0d).
    Fails closed without the change.
    """
    import json

    claims_path = REPO_ROOT / "kb" / "claims.jsonl"
    claims = [
        json.loads(line)
        for line in claims_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    claim_urls = {c.get("source_url", "") for c in claims}

    expected: dict[str, str] = {
        # entry_id -> source_url from issue #11 watch
        "nsa-cnsa-2-0": "https://www.nsa.gov/Cybersecurity/Post-Quantum-Cybersecurity-Resources/",
        "anssi-pqc": "https://messervices.cyber.gouv.fr/guides/en-follow-position-paper-post-quantum-cryptography",
        "rbi-rural-coop-bank-branch-authorisation-2026": "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13793&Mode=0",
        "rbi-urban-coop-bank-branch-authorisation-2026": "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13792&Mode=0",
        "rbi-regional-rural-bank-branch-authorisation-2026": "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13791&Mode=0",
        "rbi-local-area-bank-branch-authorisation-2026": "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13790&Mode=0",
        "rbi-payments-bank-branch-authorisation-2026": "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13789&Mode=0",
        "rbi-small-finance-bank-branch-authorisation-2026": "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13788&Mode=0",
        "rbi-commercial-bank-branch-authorisation-2026": "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13787&Mode=0",
        "rbi-swap-facility-fcnr-b-deposits": "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13786&Mode=0",
        "rbi-rural-coop-bank-concentration-risk-repeal-2026": "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13785&Mode=0",
        "rbi-rural-coop-bank-credit-facilities-amendment-2026": "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13784&Mode=0",
        "cert-in-advisories": "https://www.cert-in.org.in/",
    }
    expected_ids: dict[str, str] = {
        "nsa-cnsa-2-0": "nsa-cnsa-2-0:8f1ec1d98b62",
        "anssi-pqc": "anssi-pqc:c60fb7b2efd4",
        "rbi-rural-coop-bank-branch-authorisation-2026": "rbi-circulars:ca4ae0cedb0d",
        "rbi-urban-coop-bank-branch-authorisation-2026": "rbi-circulars:ff73302e0994",
        "rbi-regional-rural-bank-branch-authorisation-2026": "rbi-circulars:56b6cdf25e5e",
        "rbi-local-area-bank-branch-authorisation-2026": "rbi-circulars:d3d9a663d938",
        "rbi-payments-bank-branch-authorisation-2026": "rbi-circulars:4c49bd7713d4",
        "rbi-small-finance-bank-branch-authorisation-2026": "rbi-circulars:901a903f22fd",
        "rbi-commercial-bank-branch-authorisation-2026": "rbi-circulars:ff50a2637c76",
        "rbi-swap-facility-fcnr-b-deposits": "rbi-circulars:c0c2336cfe13",
        "rbi-rural-coop-bank-concentration-risk-repeal-2026": "rbi-circulars:77eeb7bcd94e",
        "rbi-rural-coop-bank-credit-facilities-amendment-2026": "rbi-circulars:ddb94555a4e9",
        "cert-in-advisories": "cert-in-advisories:056383dd1ceb",
    }

    missing_claims = [u for u in expected.values() if u not in claim_urls]
    assert not missing_claims, f"Issue #11: missing claims for URLs: {missing_claims}"

    for entry_id, expected_url in expected.items():
        entry_file = (
            REPO_ROOT / "kb" / "entries" / "compliance" / f"{entry_id}.md"
        )
        if not entry_file.exists():
            entry_file = REPO_ROOT / "kb" / "entries" / "standards" / f"{entry_id}.md"
        if not entry_file.exists():
            entry_file = REPO_ROOT / "kb" / "entries" / "migration" / f"{entry_id}.md"
        assert entry_file.exists(), f"Issue #11: missing entry {entry_id}"

        raw = entry_file.read_text(encoding="utf-8")
        assert expected_url in raw, (
            f"Issue #11: entry {entry_id} missing watch URL {expected_url}"
        )
        assert expected_ids[entry_id] in raw, (
            f"Issue #11: entry {entry_id} missing source ID {expected_ids[entry_id]}"
        )

        # At least one claim tied to this entry must use the expected watch URL.
        watch_claims = [
            c
            for c in claims
            if c.get("entry_id") == entry_id and c["source_url"] == expected_url
        ]
        assert watch_claims, (
            f"Issue #11: entry {entry_id} has no claim for watch URL {expected_url}"
        )

        frontmatter = _split_frontmatter(raw)
        assert frontmatter.get("id") == entry_id
        sources = cast(list[object], frontmatter.get("sources", []))
        assert isinstance(sources, list) and len(sources) >= 1
        first_source = cast(dict[str, object], sources[0])
        assert first_source.get("url") == expected_url
        assert first_source.get("sha256") is None
        assert first_source.get("r2_key") is None
        assert first_source.get("snapshot_status") == "pending"
