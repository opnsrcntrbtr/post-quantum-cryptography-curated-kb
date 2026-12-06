"""Ralph curation runner: inbox filtering, credibility scoring, and staging."""

from __future__ import annotations

import json
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError

from pqc_kb.credibility import load_credibility_config, score_candidate
from pqc_kb.llm import LLMClient
from pqc_kb.loader import load_claims, load_ralph_state
from pqc_kb.locking import RalphLock
from pqc_kb.ralph.synthesize import render_pr_markdown, synthesize_candidate
from pqc_kb.schemas import AtomicClaim, DocType, OnDemandRunConfig, QueueItem, RalphState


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


_EXT_TO_DOC_TYPE: dict[str, DocType] = {
    ".pdf": "pdf",
    ".html": "html",
    ".htm": "html",
    ".txt": "rfc_txt",
    ".json": "json",
    ".md": "markdown",
}


def _load_local_snapshot(root: Path, r2_key: str | None) -> tuple[bytes, DocType] | None:
    if not r2_key:
        return None
    snapshots_root = (root / ".cache" / "snapshots").resolve()
    candidate = (snapshots_root / r2_key).resolve()
    if not candidate.is_relative_to(snapshots_root) or not candidate.is_file():
        return None
    doc_type = _EXT_TO_DOC_TYPE.get(candidate.suffix.lower(), "html")
    return candidate.read_bytes(), doc_type


def run_curate(
    root: Path,
    config: OnDemandRunConfig,
    synthesize: bool = False,
    llm: LLMClient | None = None,
) -> CurateReport:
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
        claims_path = root / "kb" / "claims.jsonl"
        existing_claims: list[AtomicClaim] = (
            load_claims(claims_path)
            if (synthesize and llm is not None and claims_path.is_file())
            else []
        )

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
                    payload_obj: dict[str, object] = {
                        "item": item.model_dump(mode="json"),
                        "credibility_score": score,
                        "branch_mode": branch_mode,
                        "staged_at": datetime.now(UTC).isoformat(),
                    }
                    if synthesize and llm is not None:
                        snap = _load_local_snapshot(root, item.r2_key)
                        if snap is not None:
                            snapshot_bytes, doc_type = snap
                            try:
                                extraction, scorecard = synthesize_candidate(
                                    item,
                                    snapshot_bytes,
                                    doc_type,
                                    llm,
                                    existing_claims=existing_claims,
                                )
                            except (ValidationError, ValueError, RuntimeError, OSError) as exc:
                                errors.append(f"{item.id}: synthesis failed: {exc}")
                                payload_obj["synthesis_error"] = str(exc)
                            else:
                                payload_obj["scorecard"] = scorecard.model_dump(mode="json")
                                payload_obj["extraction"] = extraction.model_dump(mode="json")
                                payload_obj["pr_markdown"] = render_pr_markdown(
                                    extraction, scorecard
                                )
                    payload = json.dumps(payload_obj, indent=2)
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
