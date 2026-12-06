"""Fail-closed verbatim quote-span grounding, contradiction, and staleness checks."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

from pydantic import BaseModel

from pqc_kb.schemas import (
    AtomicClaim,
    EntryFrontmatter,
    EntryStatus,
    QuoteAnchor,
    StanceDivergence,
)

_MULTI_VALUED_PREDICATES: frozenset[str] = frozenset(
    {
        "mandates",
        "defines",
        "includes",
        "supports",
        "recommends",
        "covers",
        "references",
        "specifies",
    }
)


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


def align_quote_span(
    quote_span: str,
    snapshot_text: str,
    *,
    min_score: float = 95.0,
    section_id: str | None = None,
    page: int | None = None,
) -> QuoteAnchor | None:
    """Align `quote_span` against `snapshot_text` using exact match then fuzzy fallback.

    Returns a `QuoteAnchor` if exact normalized substring matches (score 100.0) or if
    `rapidfuzz.fuzz.partial_ratio_alignment` achieves `score >= min_score`; otherwise
    fails closed and returns `None`.
    """
    norm_quote = normalize_whitespace(quote_span)
    norm_snapshot = normalize_whitespace(snapshot_text)
    if not norm_quote or not norm_snapshot:
        return None

    exact_idx = norm_snapshot.find(norm_quote)
    if exact_idx != -1:
        return QuoteAnchor(
            section_id=section_id,
            page=page,
            char_start=exact_idx,
            char_end=exact_idx + len(norm_quote),
            match_score=100.0,
        )

    try:
        from rapidfuzz import fuzz
    except ImportError:
        return None

    alignment = fuzz.partial_ratio_alignment(
        norm_quote,
        norm_snapshot,
        score_cutoff=min_score,
    )
    if alignment is None or float(alignment.score) < min_score:
        return None

    score = min(100.0, max(0.0, round(float(alignment.score), 2)))
    return QuoteAnchor(
        section_id=section_id,
        page=page,
        char_start=int(alignment.dest_start),
        char_end=int(alignment.dest_end),
        match_score=score,
    )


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
            distinct_entries = {c.entry_id for c in group}
            if len(distinct_entries) == 1 and predicate.lower() in _MULTI_VALUED_PREDICATES:
                continue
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


def classify_claim_conflicts(
    claims: list[AtomicClaim],
) -> tuple[list[ContradictionWarning], list[StanceDivergence]]:
    """Separate true contradictions from jurisdictional stance divergences."""
    grouped: dict[tuple[str, str], list[AtomicClaim]] = defaultdict(list)
    for claim in claims:
        if claim.status != "active":
            continue
        grouped[(claim.subject_entity, claim.predicate)].append(claim)

    contradictions: list[ContradictionWarning] = []
    divergences: list[StanceDivergence] = []

    for (subject_entity, predicate), group in grouped.items():
        distinct_texts = {normalize_whitespace(c.claim_text) for c in group}
        if len(distinct_texts) <= 1:
            continue

        claim_ids = [c.claim_id for c in group]
        all_have_jurisdiction = all(c.jurisdiction is not None for c in group)
        jurisdictions = list(
            dict.fromkeys(c.jurisdiction for c in group if c.jurisdiction is not None)
        )

        # Check whether each jurisdiction is internally consistent when all have jurisdictions.
        per_jurisdiction_consistent = True
        if all_have_jurisdiction:
            by_jur: dict[str, set[str]] = defaultdict(set)
            for c in group:
                if c.jurisdiction is not None:
                    by_jur[c.jurisdiction].add(normalize_whitespace(c.claim_text))
            per_jurisdiction_consistent = all(len(texts) == 1 for texts in by_jur.values())

        if all_have_jurisdiction and len(jurisdictions) > 1 and per_jurisdiction_consistent:
            stances = list(dict.fromkeys(c.stance for c in group if c.stance is not None))
            divergences.append(
                StanceDivergence(
                    subject_entity=subject_entity,
                    predicate=predicate,
                    jurisdictions=jurisdictions,
                    stances=stances,
                    claim_ids=claim_ids,
                    message=(
                        f"Jurisdictional stance divergence for ({subject_entity}, {predicate}) "
                        f"across {', '.join(jurisdictions)}"
                    ),
                )
            )
        else:
            distinct_entries = {c.entry_id for c in group}
            if len(distinct_entries) == 1 and predicate.lower() in _MULTI_VALUED_PREDICATES:
                continue
            entry_ids = list(dict.fromkeys(c.entry_id for c in group))
            contradictions.append(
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

    return contradictions, divergences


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
