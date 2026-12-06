"""Offline unit tests for Ralph curate and audit runners."""

import json
import shutil
from pathlib import Path

import pytest

from pqc_kb.loader import load_ralph_state
from pqc_kb.locking import LockAcquisitionError, RalphLock
from pqc_kb.ralph.audit import run_audit
from pqc_kb.ralph.curate import run_curate
from pqc_kb.schemas import (
    AtomicClaim,
    CredibilityTier,
    EntryDomain,
    OnDemandRunConfig,
    QueueItem,
    RalphState,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _setup_workspace(tmp_path: Path) -> Path:
    (tmp_path / "config").mkdir(parents=True)
    _ = shutil.copy(
        REPO_ROOT / "config" / "credibility.yaml",
        tmp_path / "config" / "credibility.yaml",
    )
    (tmp_path / "queue").mkdir(parents=True)
    _ = (tmp_path / "queue" / "ralph_state.json").write_text(
        RalphState().model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    (tmp_path / "kb" / "entries" / "standards").mkdir(parents=True)
    (tmp_path / "kb" / "entries" / "compliance").mkdir(parents=True)
    return tmp_path


def _make_queue_item(
    item_id: str,
    *,
    source_id: str = "nist-pqc",
    tier: CredibilityTier = "T1",
    domain: EntryDomain = "standards",
    url: str | None = None,
) -> QueueItem:
    return QueueItem(
        id=item_id,
        source_id=source_id,
        url=url or f"https://example.com/{item_id}",
        title=f"Title {item_id}",
        tier=tier,
        domain=domain,
        discovered_at="2026-12-06T00:00:00Z",
    )


def _write_inbox(root: Path, items: list[QueueItem]) -> None:
    content = "".join(item.model_dump_json() + "\n" for item in items)
    _ = (root / "queue" / "inbox.jsonl").write_text(content, encoding="utf-8")


def _write_entry(
    root: Path,
    *,
    entry_id: str,
    domain: EntryDomain,
    last_verified_at: str,
    status: str = "active",
) -> None:
    path = root / "kb" / "entries" / domain / f"{entry_id}.md"
    content = (
        "---\n"
        f'id: "{entry_id}"\n'
        f'title: "{entry_id} title"\n'
        f'domain: "{domain}"\n'
        f'status: "{status}"\n'
        'credibility_tier: "T1"\n'
        "credibility_score: 90\n"
        'as_of: "2026-12-06"\n'
        'published_at: "2026-01-01"\n'
        f'last_verified_at: "{last_verified_at}"\n'
        "sources:\n"
        '  - url: "https://example.com/spec"\n'
        "---\n\n"
        "Body text.\n"
    )
    _ = path.write_text(content, encoding="utf-8")


def test_run_curate_empty_inbox(tmp_path: Path) -> None:
    root = _setup_workspace(tmp_path)
    report = run_curate(root, OnDemandRunConfig(mode="curate"))
    assert report.processed == 0
    assert report.qualified == []
    assert report.rejected == []
    assert report.skipped == 0
    assert report.branch_mode is True


def test_run_curate_qualifies_and_rejects_and_updates_state(tmp_path: Path) -> None:
    root = _setup_workspace(tmp_path)
    items = [
        _make_queue_item("nist-pqc:111", source_id="nist-pqc", tier="T1", domain="standards"),
        _make_queue_item("blog:222", source_id="vendor-blog", tier="T2", domain="migration"),
        _make_queue_item("liboqs:333", source_id="liboqs", tier="T3", domain="implementations"),
    ]
    _write_inbox(root, items)

    report = run_curate(root, OnDemandRunConfig(mode="curate", publish=False))
    assert report.dry_run is False
    assert report.branch_mode is True
    assert report.processed == 3
    assert report.qualified == ["nist-pqc:111", "liboqs:333"]
    assert report.rejected == ["blog:222"]
    assert report.skipped == 0
    assert report.errors == []

    # Qualified staged
    staged_1 = root / "queue" / "staging" / "nist-pqc:111.json"
    staged_3 = root / "queue" / "staging" / "liboqs:333.json"
    assert staged_1.is_file()
    assert staged_3.is_file()
    staged_data = json.loads(staged_1.read_text(encoding="utf-8"))
    assert staged_data["credibility_score"] == 90
    assert staged_data["branch_mode"] is True

    # Rejected written
    rejected_lines = (root / "queue" / "rejected.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(rejected_lines) == 1
    assert QueueItem.model_validate_json(rejected_lines[0]).id == "blog:222"

    # Inbox emptied
    assert (root / "queue" / "inbox.jsonl").read_text(encoding="utf-8") == ""

    # State updated
    state = load_ralph_state(root / "queue" / "ralph_state.json")
    assert state.last_mode == "curate"
    assert state.processed_count == 3
    assert state.rejected_count == 1


def test_run_curate_filters_max_items_and_dry_run(tmp_path: Path) -> None:
    root = _setup_workspace(tmp_path)
    items = [
        _make_queue_item("nist:1", source_id="nist-pqc", tier="T1", domain="standards"),
        _make_queue_item("nist:2", source_id="nist-pqc", tier="T1", domain="standards"),
        _make_queue_item("rbi:3", source_id="rbi", tier="T1", domain="compliance"),
    ]
    _write_inbox(root, items)

    dry_report = run_curate(
        root,
        OnDemandRunConfig(
            mode="curate",
            source_id="nist-pqc",
            domain="standards",
            max_items=1,
            publish=True,
            dry_run=True,
        ),
    )
    assert dry_report.dry_run is True
    assert dry_report.branch_mode is False
    assert dry_report.processed == 1
    assert dry_report.qualified == ["nist:1"]
    assert dry_report.skipped == 2
    assert not (root / "queue" / "staging").exists()
    assert len((root / "queue" / "inbox.jsonl").read_text(encoding="utf-8").splitlines()) == 3

    # Now run for real with max_items=1
    real_report = run_curate(
        root,
        OnDemandRunConfig(mode="curate", source_id="nist-pqc", max_items=1),
    )
    assert real_report.processed == 1
    remaining = (root / "queue" / "inbox.jsonl").read_text(encoding="utf-8").splitlines()
    assert [QueueItem.model_validate_json(line).id for line in remaining] == ["nist:2", "rbi:3"]


def test_run_curate_and_audit_respect_lock(tmp_path: Path) -> None:
    root = _setup_workspace(tmp_path)
    with RalphLock(root, mode="watch"):
        with pytest.raises(LockAcquisitionError):
            _ = run_curate(root, OnDemandRunConfig(mode="curate", dry_run=False))
        with pytest.raises(LockAcquisitionError):
            _ = run_audit(root, OnDemandRunConfig(mode="audit", dry_run=False))


def test_run_audit_checks_and_filtering(tmp_path: Path) -> None:
    root = _setup_workspace(tmp_path)
    _write_entry(root, entry_id="stale-std", domain="standards", last_verified_at="2020-01-01")
    _write_entry(root, entry_id="fresh-cmp", domain="compliance", last_verified_at="2026-12-06")

    claims = [
        AtomicClaim(
            claim_id="clm-1",
            entry_id="stale-std",
            subject_entity="ML-KEM",
            predicate="status",
            claim_text="Draft",
            quote_span="Draft",
            quote_verified=False,
            source_url="https://example.com/1",
            credibility_tier="T1",
            as_of="2026-12-06",
        ),
        AtomicClaim(
            claim_id="clm-2",
            entry_id="fresh-cmp",
            subject_entity="ML-KEM",
            predicate="status",
            claim_text="Final",
            quote_span="Final",
            quote_verified=True,
            source_url="https://example.com/2",
            source_sha256="deadbeef",
            credibility_tier="T1",
            as_of="2026-12-06",
        ),
    ]
    _ = (root / "kb" / "claims.jsonl").write_text(
        "".join(c.model_dump_json() + "\n" for c in claims),
        encoding="utf-8",
    )

    full_report = run_audit(root, OnDemandRunConfig(mode="audit", dry_run=True), max_age_days=90)
    assert full_report.dry_run is True
    assert full_report.entries_checked == 2
    assert [w.entry_id for w in full_report.stale_entries] == ["stale-std"]
    assert len(full_report.contradictions) == 1
    assert full_report.unverified_claim_ids == ["clm-1"]
    assert load_ralph_state(root / "queue" / "ralph_state.json").last_mode is None

    filtered_report = run_audit(
        root,
        OnDemandRunConfig(mode="audit", domain="compliance", dry_run=False),
        max_age_days=90,
    )
    assert filtered_report.entries_checked == 1
    assert filtered_report.stale_entries == []
    assert filtered_report.contradictions == []
    assert filtered_report.divergences == []
    assert filtered_report.unverified_claim_ids == []
    assert load_ralph_state(root / "queue" / "ralph_state.json").last_mode == "audit"


def test_run_audit_separates_divergences_and_ignores_additive_multivalued(
    tmp_path: Path,
) -> None:
    root = _setup_workspace(tmp_path)
    _write_entry(root, entry_id="nsa-cnsa", domain="compliance", last_verified_at="2026-12-06")
    _write_entry(root, entry_id="eu-bsi", domain="compliance", last_verified_at="2026-12-06")

    claims = [
        AtomicClaim(
            claim_id="clm-div-1",
            entry_id="nsa-cnsa",
            subject_entity="PQC Key Establishment",
            predicate="hybrid_policy",
            claim_text="NSA CNSA 2.0 prefers pure PQC.",
            quote_span="NSA CNSA 2.0 prefers pure PQC.",
            quote_verified=True,
            source_url="https://example.gov/cnsa",
            source_sha256="aaa",
            credibility_tier="T1",
            as_of="2026-12-06",
            jurisdiction="US_NSA",
            stance="pure_pqc",
        ),
        AtomicClaim(
            claim_id="clm-div-2",
            entry_id="eu-bsi",
            subject_entity="PQC Key Establishment",
            predicate="hybrid_policy",
            claim_text="BSI requires hybrid PQC.",
            quote_span="BSI requires hybrid PQC.",
            quote_verified=True,
            source_url="https://example.eu/bsi",
            source_sha256="bbb",
            credibility_tier="T1",
            as_of="2026-12-06",
            jurisdiction="EU_BSI",
            stance="hybrid_required",
        ),
        AtomicClaim(
            claim_id="clm-mv-1",
            entry_id="nsa-cnsa",
            subject_entity="CNSA 2.0",
            predicate="mandates",
            claim_text="Mandates ML-KEM-1024.",
            quote_span="Mandates ML-KEM-1024.",
            quote_verified=True,
            source_url="https://example.gov/cnsa",
            source_sha256="aaa",
            credibility_tier="T1",
            as_of="2026-12-06",
        ),
        AtomicClaim(
            claim_id="clm-mv-2",
            entry_id="nsa-cnsa",
            subject_entity="CNSA 2.0",
            predicate="mandates",
            claim_text="Mandates ML-DSA-87.",
            quote_span="Mandates ML-DSA-87.",
            quote_verified=True,
            source_url="https://example.gov/cnsa",
            source_sha256="aaa",
            credibility_tier="T1",
            as_of="2026-12-06",
        ),
    ]
    _ = (root / "kb" / "claims.jsonl").write_text(
        "".join(c.model_dump_json() + "\n" for c in claims),
        encoding="utf-8",
    )

    report = run_audit(root, OnDemandRunConfig(mode="audit", dry_run=True), max_age_days=90)
    assert report.contradictions == []
    assert len(report.divergences) == 1
    assert report.divergences[0].subject_entity == "PQC Key Establishment"
    assert report.divergences[0].jurisdictions == ["US_NSA", "EU_BSI"]
