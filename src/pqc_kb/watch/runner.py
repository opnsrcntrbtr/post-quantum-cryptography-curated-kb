"""Watch runner orchestrating source polling, deduplication, snapshotting, and queue updates."""

from __future__ import annotations

import json
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path

import httpx

from pqc_kb.loader import load_ralph_state, load_source_registry
from pqc_kb.locking import RalphLock
from pqc_kb.schemas import OnDemandRunConfig, QueueItem, RalphState, SourceRegistryEntry
from pqc_kb.storage.r2 import (
    LocalSnapshotStore,
    R2Config,
    R2SnapshotStore,
    SnapshotStore,
    build_r2_key,
    compute_sha256,
)
from pqc_kb.watch.adapters import fetch_direct_url, poll_source
from pqc_kb.watch.models import RawCandidate, SeenLedger, WatchReport


def load_seen_ledger(path: Path) -> SeenLedger:
    """Load `queue/seen.json`, returning an empty ledger if missing."""
    if not path.exists():
        return SeenLedger(as_of=datetime.now(UTC).date().isoformat())
    raw = json.loads(path.read_text(encoding="utf-8"))
    return SeenLedger.model_validate(raw)


def save_seen_ledger(path: Path, ledger: SeenLedger) -> None:
    """Persist `SeenLedger` to `queue/seen.json`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(ledger.model_dump_json(indent=2) + "\n", encoding="utf-8")


def _select_sources(
    sources: list[SourceRegistryEntry],
    config: OnDemandRunConfig,
) -> list[SourceRegistryEntry]:
    selected: list[SourceRegistryEntry] = []
    for src in sources:
        if not src.enabled:
            continue
        if config.source_id is not None and src.id != config.source_id:
            continue
        if config.domain is not None and src.domain != config.domain:
            continue
        selected.append(src)
    return selected


def _resolve_store(
    root: Path,
    *,
    dry_run: bool,
    explicit_store: SnapshotStore | None,
) -> SnapshotStore | None:
    if explicit_store is not None:
        return explicit_store
    if dry_run:
        return None
    r2_cfg = R2Config.from_env()
    if r2_cfg is not None:
        return R2SnapshotStore(r2_cfg)
    return LocalSnapshotStore(root / ".cache" / "snapshots")


def _candidate_id(source_id: str, sha256: str | None, url: str) -> str:
    if sha256 is not None:
        return f"{source_id}:{sha256[:12]}"
    url_digest = compute_sha256(url.encode("utf-8"))
    return f"{source_id}:{url_digest[:12]}"


def run_watch(
    root: Path,
    config: OnDemandRunConfig,
    *,
    client: httpx.Client | None = None,
    store: SnapshotStore | None = None,
) -> WatchReport:
    """Execute a scheduled or on-demand watch run."""
    lock_ctx = nullcontext() if config.dry_run else RalphLock(root, mode="watch")

    with lock_ctx:
        seen_path = root / "queue" / "seen.json"
        inbox_path = root / "queue" / "inbox.jsonl"
        state_path = root / "queue" / "ralph_state.json"

        ledger = load_seen_ledger(seen_path)
        active_store = _resolve_store(root, dry_run=config.dry_run, explicit_store=store)

        candidates: list[RawCandidate] = []
        errors: list[str] = []
        sources_polled = 0

        own_client = client is None
        http_client = client or httpx.Client(
            timeout=20.0,
            headers={"User-Agent": "pqc-kb-watch/0.1"},
        )
        try:
            if config.url is not None:
                sources_polled = 1
                try:
                    candidates.append(
                        fetch_direct_url(
                            config.url,
                            http_client,
                            domain=config.domain or "standards",
                        )
                    )
                except Exception as exc:
                    errors.append(f"url:{config.url}: {exc}")
            else:
                registry = load_source_registry(root / "sources" / "registry.yaml")
                targets = _select_sources(registry.sources, config)
                if config.source_id is not None and not targets:
                    errors.append(f"No enabled source found with id={config.source_id!r}")
                for src in targets:
                    sources_polled += 1
                    try:
                        candidates.extend(poll_source(src, http_client))
                    except Exception as exc:
                        errors.append(f"{src.id}: {exc}")
        finally:
            if own_client:
                http_client.close()

        new_items: list[QueueItem] = []
        urgent_items: list[QueueItem] = []
        skipped_duplicates = 0
        now_iso = datetime.now(UTC).isoformat()

        for cand in candidates:
            if len(new_items) >= config.max_items:
                break

            if cand.url in ledger.urls:
                skipped_duplicates += 1
                continue

            raw_bytes = cand.raw_bytes
            sha256: str | None = None
            r2_key: str | None = None

            if raw_bytes is not None:
                sha256 = compute_sha256(raw_bytes)
                if sha256 in ledger.hashes:
                    skipped_duplicates += 1
                    continue
                if active_store is not None:
                    snap = active_store.put_snapshot(
                        raw_bytes,
                        cand.doc_type,
                        source_url=cand.url,
                    )
                    sha256 = snap.sha256
                    r2_key = snap.r2_key
                else:
                    r2_key = build_r2_key(sha256, cand.doc_type)

            item = QueueItem(
                id=_candidate_id(cand.source_id, sha256, cand.url),
                source_id=cand.source_id,
                url=cand.url,
                title=cand.title,
                tier=cand.tier,
                domain=cand.domain,
                discovered_at=now_iso,
                sha256=sha256,
                r2_key=r2_key,
                priority=cand.priority,
            )
            new_items.append(item)
            if item.priority == "urgent":
                urgent_items.append(item)

            if not config.dry_run:
                ledger.urls[cand.url] = sha256 or item.id
                if sha256 is not None:
                    ledger.hashes[sha256] = cand.url

        if not config.dry_run and new_items:
            inbox_path.parent.mkdir(parents=True, exist_ok=True)
            with inbox_path.open("a", encoding="utf-8") as fh:
                for item in new_items:
                    _ = fh.write(item.model_dump_json() + "\n")
            ledger.as_of = datetime.now(UTC).date().isoformat()
            save_seen_ledger(seen_path, ledger)

        if not config.dry_run:
            state = load_ralph_state(state_path) if state_path.exists() else RalphState()
            updated_state = state.model_copy(
                update={
                    "last_run_at": now_iso,
                    "last_mode": "watch",
                    "processed_count": state.processed_count + len(new_items),
                }
            )
            state_path.parent.mkdir(parents=True, exist_ok=True)
            state_path.write_text(updated_state.model_dump_json(indent=2) + "\n", encoding="utf-8")

        return WatchReport(
            dry_run=config.dry_run,
            sources_polled=sources_polled,
            candidates_found=len(candidates),
            new_items=new_items,
            urgent_items=urgent_items,
            skipped_duplicates=skipped_duplicates,
            errors=errors,
        )
