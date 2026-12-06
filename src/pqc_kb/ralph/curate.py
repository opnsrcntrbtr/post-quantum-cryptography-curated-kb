"""Ralph curation runner: inbox filtering, credibility scoring, and staging."""

from __future__ import annotations

import json
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError

from pqc_kb.credibility import load_credibility_config, score_candidate
from pqc_kb.loader import load_ralph_state
from pqc_kb.locking import RalphLock
from pqc_kb.schemas import OnDemandRunConfig, QueueItem, RalphState


class CurateReport(BaseModel):
    """Structured summary of a Ralph curation run."""

    mode: Literal["curate"] = "curate"
    dry_run: bool
    branch_mode: bool
    processed: int
    qualified: list[str]
    rejected: list[str]
    skipped: int
    errors: list[str]


def _matches_filter(item: QueueItem, config: OnDemandRunConfig) -> bool:
    if config.source_id is not None and item.source_id != config.source_id:
        return False
    if config.domain is not None and item.domain != config.domain:
        return False
    return not (config.url is not None and item.url != config.url)


def _safe_staging_filename(item_id: str) -> str:
    return item_id.replace("/", "_") + ".json"


def run_curate(root: Path, config: OnDemandRunConfig) -> CurateReport:
    """Execute or preview a Ralph curation pass over `queue/inbox.jsonl`."""
    lock_ctx = nullcontext() if config.dry_run else RalphLock(root, mode="curate")
    branch_mode = not config.publish

    with lock_ctx:
        inbox_path = root / "queue" / "inbox.jsonl"
        rejected_path = root / "queue" / "rejected.jsonl"
        staging_dir = root / "queue" / "staging"
        state_path = root / "queue" / "ralph_state.json"
        credibility_path = root / "config" / "credibility.yaml"

        credibility_config = load_credibility_config(credibility_path)

        qualified: list[str] = []
        rejected: list[str] = []
        errors: list[str] = []
        skipped = 0
        processed = 0
        remaining_lines: list[str] = []
        staged_payloads: list[tuple[str, str]] = []
        rejected_items: list[QueueItem] = []

        if inbox_path.exists():
            raw_lines = inbox_path.read_text(encoding="utf-8").splitlines()
            for line_no, raw_line in enumerate(raw_lines, start=1):
                stripped = raw_line.strip()
                if not stripped:
                    continue
                try:
                    item = QueueItem.model_validate_json(stripped)
                except ValidationError as exc:
                    errors.append(f"inbox.jsonl:{line_no}: {exc}")
                    remaining_lines.append(stripped)
                    continue

                if not _matches_filter(item, config):
                    skipped += 1
                    remaining_lines.append(stripped)
                    continue

                if processed >= config.max_items:
                    skipped += 1
                    remaining_lines.append(stripped)
                    continue

                processed += 1
                score, qualifies = score_candidate(item.tier, [], credibility_config)
                if qualifies:
                    qualified.append(item.id)
                    payload = json.dumps(
                        {
                            "item": item.model_dump(mode="json"),
                            "credibility_score": score,
                            "branch_mode": branch_mode,
                            "staged_at": datetime.now(UTC).isoformat(),
                        },
                        indent=2,
                    )
                    staged_payloads.append((_safe_staging_filename(item.id), payload + "\n"))
                else:
                    rejected.append(item.id)
                    rejected_items.append(item)

        if not config.dry_run:
            if staged_payloads:
                staging_dir.mkdir(parents=True, exist_ok=True)
                for filename, payload in staged_payloads:
                    _ = (staging_dir / filename).write_text(payload, encoding="utf-8")

            if rejected_items:
                rejected_path.parent.mkdir(parents=True, exist_ok=True)
                with rejected_path.open("a", encoding="utf-8") as fh:
                    for item in rejected_items:
                        _ = fh.write(item.model_dump_json() + "\n")

            if inbox_path.exists():
                content = "\n".join(remaining_lines) + ("\n" if remaining_lines else "")
                _ = inbox_path.write_text(content, encoding="utf-8")

            now_iso = datetime.now(UTC).isoformat()
            state = load_ralph_state(state_path) if state_path.exists() else RalphState()
            updated_state = state.model_copy(
                update={
                    "last_run_at": now_iso,
                    "last_mode": "curate",
                    "processed_count": state.processed_count + processed,
                    "rejected_count": state.rejected_count + len(rejected),
                }
            )
            state_path.parent.mkdir(parents=True, exist_ok=True)
            _ = state_path.write_text(
                updated_state.model_dump_json(indent=2) + "\n",
                encoding="utf-8",
            )

        return CurateReport(
            dry_run=config.dry_run,
            branch_mode=branch_mode,
            processed=processed,
            qualified=qualified,
            rejected=rejected,
            skipped=skipped,
            errors=errors,
        )
