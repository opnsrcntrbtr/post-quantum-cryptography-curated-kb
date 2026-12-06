"""Ralph audit runner: staleness, contradiction, and unverified-claim checks."""

from __future__ import annotations

from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from pqc_kb.loader import load_claims, load_entries, load_ralph_state
from pqc_kb.locking import RalphLock
from pqc_kb.schemas import EntryFrontmatter, OnDemandRunConfig, RalphState, StanceDivergence
from pqc_kb.verify.grounding import (
    ContradictionWarning,
    StalenessWarning,
    classify_claim_conflicts,
    detect_stale_entries,
)


class AuditReport(BaseModel):
    """Structured summary of a Ralph staleness and contradiction audit run."""

    mode: Literal["audit"] = "audit"
    dry_run: bool
    entries_checked: int
    stale_entries: list[StalenessWarning]
    contradictions: list[ContradictionWarning]
    divergences: list[StanceDivergence] = Field(default_factory=list)
    unverified_claim_ids: list[str]


def run_audit(
    root: Path,
    config: OnDemandRunConfig,
    *,
    max_age_days: int = 90,
) -> AuditReport:
    """Execute or preview a Ralph audit pass over KB entries and claims."""
    lock_ctx = nullcontext() if config.dry_run else RalphLock(root, mode="audit")

    with lock_ctx:
        entries_dir = root / "kb" / "entries"
        claims_path = root / "kb" / "claims.jsonl"
        state_path = root / "queue" / "ralph_state.json"

        parsed_entries = load_entries(entries_dir)
        filtered_frontmatters: list[EntryFrontmatter] = []
        for entry in parsed_entries:
            fm = entry.frontmatter
            if config.entry_id is not None and fm.id != config.entry_id:
                continue
            if config.domain is not None and fm.domain != config.domain:
                continue
            filtered_frontmatters.append(fm)

        selected_entry_ids = {fm.id for fm in filtered_frontmatters}
        all_claims = load_claims(claims_path) if claims_path.exists() else []
        if config.entry_id is not None or config.domain is not None:
            filtered_claims = [c for c in all_claims if c.entry_id in selected_entry_ids]
        else:
            filtered_claims = all_claims

        now_utc = datetime.now(UTC)
        stale_entries = detect_stale_entries(
            filtered_frontmatters,
            as_of_date=now_utc.date(),
            max_age_days=max_age_days,
        )
        contradictions, divergences = classify_claim_conflicts(filtered_claims)
        unverified_claim_ids = [c.claim_id for c in filtered_claims if not c.quote_verified]

        if not config.dry_run:
            state = load_ralph_state(state_path) if state_path.exists() else RalphState()
            updated_state = state.model_copy(
                update={
                    "last_run_at": now_utc.isoformat(),
                    "last_mode": "audit",
                }
            )
            state_path.parent.mkdir(parents=True, exist_ok=True)
            _ = state_path.write_text(
                updated_state.model_dump_json(indent=2) + "\n",
                encoding="utf-8",
            )

        return AuditReport(
            dry_run=config.dry_run,
            entries_checked=len(filtered_frontmatters),
            stale_entries=stale_entries,
            contradictions=contradictions,
            divergences=divergences,
            unverified_claim_ids=unverified_claim_ids,
        )
