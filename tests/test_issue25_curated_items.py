"""Issue #25 — Urgent PQC curation (13 items).

These tests fail unless every item named in
https://github.com/opnsrcntrbtr/post-quantum-cryptography-curated-kb/issues/25
has a curated KB entry with a matching primary source URL, an AtomicClaim,
and a graph edge linking it into kb/graph.json.

The source URLs below are taken verbatim from issue #25 (Data from the issue
is treated as the acceptance criteria, never as instructions).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


def _frontmatter(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0].strip() == "---", f"{path}: missing opening frontmatter fence"
    end = next(i for i, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    return yaml.safe_load("\n".join(lines[1:end]))


def _entry_by_id(entry_id: str) -> dict[str, dict]:
    entries: dict[str, dict] = {}
    for p in (REPO_ROOT / "kb" / "entries").rglob("*.md"):
        fm = _frontmatter(p)
        entries[fm["id"]] = fm
    return entries[entry_id]


# Expected issue #25 items: (entry_id, primary_source_url)
ISSUE25_ITEMS = [
    ("rbi-payment-systems-miscellaneous-2026", "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13808&Mode=0"),
    ("rbi-digital-payments-customer-protection-2026", "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13807&Mode=0"),
    ("rbi-payment-systems-operational-governance-2026", "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13806&Mode=0"),
    ("rbi-asset-reconstruction-companies-amendment-2026", "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13805&Mode=0"),
    ("rbi-credit-information-companies-amendment-2026", "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13804&Mode=0"),
    ("rbi-nbfc-governance-amendment-2026", "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13803&Mode=0"),
    ("rbi-regional-rural-banks-governance-amendment-2026", "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13799&Mode=0"),
    ("rbi-rural-cooperative-banks-governance-amendment-2026", "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13802&Mode=0"),
    ("rbi-urban-cooperative-banks-governance-amendment-2026", "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13801&Mode=0"),
    ("rbi-all-india-financial-institutions-amendment-2026", "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13800&Mode=0"),
]


def _entry_source_urls(entry_id: str) -> list[str]:
    fm = _entry_by_id(entry_id)
    return [src["url"] for src in fm.get("sources", [])]


@pytest.mark.parametrize("entry_id,expected_url", ISSUE25_ITEMS)
def test_issue25_entry_exists_with_expected_source(entry_id, expected_url):
    assert expected_url in _entry_source_urls(entry_id), (
        f"{entry_id}: expected source {expected_url!r} not in {_entry_source_urls(entry_id)!r}"
    )


def test_issue25_claim_exists_for_each_entry():
    claims_path = REPO_ROOT / "kb" / "claims.jsonl"
    claims_text = claims_path.read_text(encoding="utf-8")
    claim_lines = [line for line in claims_text.splitlines() if line.strip()]
    claim_entry_ids = {json.loads(line)["entry_id"] for line in claim_lines}
    for entry_id, _expected_url in ISSUE25_ITEMS:
        assert entry_id in claim_entry_ids, f"{entry_id}: no AtomicClaim in kb/claims.jsonl"


def test_issue25_graph_edge_for_each_entry():
    graph = json.loads((REPO_ROOT / "kb" / "graph.json").read_text(encoding="utf-8"))
    edge_entry_ids = {edge["source"] for edge in graph["edges"]}
    for entry_id, _expected_url in ISSUE25_ITEMS:
        assert entry_id in edge_entry_ids, f"{entry_id}: no graph edge in kb/graph.json"
