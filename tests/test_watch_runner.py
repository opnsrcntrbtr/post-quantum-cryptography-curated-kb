from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
import respx

from pqc_kb.locking import LockAcquisitionError, RalphLock
from pqc_kb.schemas import OnDemandRunConfig
from pqc_kb.storage.r2 import LocalSnapshotStore
from pqc_kb.watch.runner import run_watch


def _setup_minimal_repo(root: Path) -> None:
    (root / "sources").mkdir(parents=True)
    (root / "queue").mkdir(parents=True)
    (root / "queue" / "inbox.jsonl").write_text("", encoding="utf-8")
    (root / "queue" / "ralph_state.json").write_text(
        json.dumps({"schema_version": "1.0", "processed_count": 0, "rejected_count": 0}),
        encoding="utf-8",
    )
    (root / "sources" / "registry.yaml").write_text(
        """as_of: "2026-12-06"
source: "test"
sources:
  - id: "test-nist"
    name: "Test NIST"
    tier: "T1"
    domain: "standards"
    adapter: "html_watch"
    url: "https://example.test/nist-pqc"
    enabled: true
    poll_cadence: "daily"
""",
        encoding="utf-8",
    )


def test_ralph_lock_prevents_concurrent_runs(tmp_path: Path) -> None:
    (tmp_path / "queue").mkdir(parents=True)
    with RalphLock(tmp_path, mode="watch"):
        assert (tmp_path / "queue" / ".ralph.lock").exists()
        with pytest.raises(LockAcquisitionError), RalphLock(tmp_path, mode="watch"):
            pass
    assert not (tmp_path / "queue" / ".ralph.lock").exists()


@respx.mock
def test_run_watch_enqueues_and_deduplicates(tmp_path: Path) -> None:
    _setup_minimal_repo(tmp_path)
    _ = respx.get("https://example.test/nist-pqc").mock(
        return_value=httpx.Response(
            200,
            text="<html><head><title>NIST PQC Update</title></head></html>",
            headers={"content-type": "text/html"},
        )
    )
    store = LocalSnapshotStore(tmp_path / ".cache" / "snapshots")
    cfg = OnDemandRunConfig(mode="watch", source_id="test-nist", max_items=10)

    first = run_watch(tmp_path, cfg, store=store)
    assert len(first.new_items) == 1
    assert len(first.urgent_items) == 1
    assert first.skipped_duplicates == 0
    assert first.new_items[0].sha256 is not None
    assert first.new_items[0].r2_key is not None
    assert (tmp_path / "queue" / "inbox.jsonl").read_text(encoding="utf-8").strip() != ""

    second = run_watch(tmp_path, cfg, store=store)
    assert len(second.new_items) == 0
    assert second.skipped_duplicates == 1


@respx.mock
def test_run_watch_dry_run_does_not_mutate_queue(tmp_path: Path) -> None:
    _setup_minimal_repo(tmp_path)
    _ = respx.get("https://example.test/nist-pqc").mock(
        return_value=httpx.Response(
            200,
            text="<html><head><title>Dry Run Page</title></head></html>",
            headers={"content-type": "text/html"},
        )
    )
    cfg = OnDemandRunConfig(mode="watch", url="https://example.test/nist-pqc", dry_run=True)

    report = run_watch(tmp_path, cfg)
    assert report.dry_run is True
    assert len(report.new_items) == 1
    assert (tmp_path / "queue" / "inbox.jsonl").read_text(encoding="utf-8") == ""
    assert not (tmp_path / "queue" / "seen.json").exists()
