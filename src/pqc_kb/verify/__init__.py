"""Fail-closed quote-span grounding, contradiction detection, and staleness checks."""

from pqc_kb.verify.grounding import (
    ContradictionWarning,
    GroundingCheckResult,
    StalenessWarning,
    align_quote_span,
    classify_claim_conflicts,
    detect_claim_contradictions,
    detect_stale_entries,
    normalize_whitespace,
    verify_claims_against_snapshots,
    verify_quote_span,
)

__all__ = [
    "ContradictionWarning",
    "GroundingCheckResult",
    "StalenessWarning",
    "align_quote_span",
    "classify_claim_conflicts",
    "detect_claim_contradictions",
    "detect_stale_entries",
    "normalize_whitespace",
    "verify_claims_against_snapshots",
    "verify_quote_span",
]
