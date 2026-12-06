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
from pqc_kb.verify.manifest import (
    KBManifest,
    ManifestFileEntry,
    ManifestVerifyResult,
    build_kb_manifest,
    verify_kb_manifest,
    write_kb_manifest,
)

__all__ = [
    "ContradictionWarning",
    "GroundingCheckResult",
    "KBManifest",
    "ManifestFileEntry",
    "ManifestVerifyResult",
    "StalenessWarning",
    "align_quote_span",
    "build_kb_manifest",
    "classify_claim_conflicts",
    "detect_claim_contradictions",
    "detect_stale_entries",
    "normalize_whitespace",
    "verify_claims_against_snapshots",
    "verify_kb_manifest",
    "verify_quote_span",
    "write_kb_manifest",
]
