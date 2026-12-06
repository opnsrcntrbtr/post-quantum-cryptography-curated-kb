"""Fail-closed verbatim quote-span grounding, contradiction, and staleness checks."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

from pydantic import BaseModel

from pqc_kb.schemas import AtomicClaim, EntryFrontmatter, EntryStatus


class GroundingCheckResult(BaseModel):
    """Result of verifying a single claim's `quote_span` against a local snapshot."""

    claim_id: str
    entry_id: str
    r2_key: str | None
    verified: bool
    reason: str


class ContradictionWarning(BaseModel):
    """Warning emitted when active claims share `(subject_entity, predicate)` but differ."""

    subject_entity: str
    predicate: str
    claim_ids: list[str]
    entry_ids: list[str]
    message: str


class StalenessWarning(BaseModel):
    """Warning emitted when a non-retired KB entry exceeds `max_age_days`."""

    entry_id: str
    last_verified_at: str
    age_days: int
    status: EntryStatus


def normalize_whitespace(text: str) -> str:
    """Collapse all whitespace runs to single spaces and strip leading/trailing space."""
    return " ".join(text.split())


def verify_quote_span(quote_span: str, snapshot_text: str) -> bool:
    """Fail-closed check that normalized `quote_span` appears in normalized `snapshot_text`."""
    norm_quote = normalize_whitespace(quote_span)
    norm_snapshot = normalize_whitespace(snapshot_text)
    if not norm_quote or not norm_snapshot:
        return False
    return norm_quote in norm_snapshot


def verify_claims_against_snapshots(
    claims: list[AtomicClaim],
    snapshot_dir: Path,
) -> list[GroundingCheckResult]:
    """Verify each claim's `quote_span` against its content-addressed snapshot file."""
    results: list[GroundingCheckResult] = []
    base_resolved = snapshot_dir.resolve()

    for claim in claims:
        if not claim.r2_key:
            results.append(
                GroundingCheckResult(
                    claim_id=claim.claim_id,
                    entry_id=claim.entry_id,
                    r2_key=claim.r2_key,
                    verified=False,
                    reason="missing r2_key",
                )
            )
            continue

        snapshot_path = (snapshot_dir / claim.r2_key).resolve()
        if not snapshot_path.is_relative_to(base_resolved):
            results.append(
                GroundingCheckResult(
                    claim_id=claim.claim_id,
                    entry_id=claim.entry_id,
                    r2_key=claim.r2_key,
                    verified=False,
                    reason="invalid r2_key path",
                )
            )
            continue

        if not snapshot_path.is_file():
            results.append(
                GroundingCheckResult(
                    claim_id=claim.claim_id,
                    entry_id=claim.entry_id,
                    r2_key=claim.r2_key,
                    verified=False,
                    reason=f"snapshot not found: {claim.r2_key}",
                )
            )
            continue

        try:
            snapshot_text = snapshot_path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            results.append(
                GroundingCheckResult(
                    claim_id=claim.claim_id,
                    entry_id=claim.entry_id,
                    r2_key=claim.r2_key,
                    verified=False,
                    reason=f"failed to read snapshot: {exc}",
                )
            )
            continue

        matched = verify_quote_span(claim.quote_span, snapshot_text)
        results.append(
            GroundingCheckResult(
                claim_id=claim.claim_id,
                entry_id=claim.entry_id,
                r2_key=claim.r2_key,
                verified=matched,
                reason=(
                    "quote_span matched snapshot"
                    if matched
                    else "quote_span not found in snapshot"
                ),
            )
        )

    return results


def detect_claim_contradictions(claims: list[AtomicClaim]) -> list[ContradictionWarning]:
    """Flag active claims sharing `(subject_entity, predicate)` with differing `claim_text`."""
    grouped: dict[tuple[str, str], list[AtomicClaim]] = defaultdict(list)
    for claim in claims:
        if claim.status != "active":
            continue
        grouped[(claim.subject_entity, claim.predicate)].append(claim)

    warnings: list[ContradictionWarning] = []
    for (subject_entity, predicate), group in grouped.items():
        distinct_texts = {normalize_whitespace(c.claim_text) for c in group}
        if len(distinct_texts) > 1:
            claim_ids = [c.claim_id for c in group]
            entry_ids = list(dict.fromkeys(c.entry_id for c in group))
            warnings.append(
                ContradictionWarning(
                    subject_entity=subject_entity,
                    predicate=predicate,
                    claim_ids=claim_ids,
                    entry_ids=entry_ids,
                    message=(
                        f"Conflicting active claims for ({subject_entity}, {predicate}): "
                        f"{len(distinct_texts)} distinct claim_text values across "
                        f"{len(group)} claims"
                    ),
                )
            )

    return warnings


def detect_stale_entries(
    entries: list[EntryFrontmatter],
    *,
    as_of_date: date,
    max_age_days: int = 90,
) -> list[StalenessWarning]:
    """Flag non-retired entries whose `last_verified_at` exceeds `max_age_days`."""
    warnings: list[StalenessWarning] = []
    for entry in entries:
        if entry.status in ("superseded", "retracted"):
            continue
        verified_date = datetime.fromisoformat(entry.last_verified_at).date()
        age_days = (as_of_date - verified_date).days
        if age_days > max_age_days:
            warnings.append(
                StalenessWarning(
                    entry_id=entry.id,
                    last_verified_at=entry.last_verified_at,
                    age_days=age_days,
                    status=entry.status,
                )
            )
    return warnings
