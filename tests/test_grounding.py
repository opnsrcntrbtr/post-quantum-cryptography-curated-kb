"""Offline unit tests for quote-span grounding, contradiction, and staleness checks."""

from datetime import date
from pathlib import Path

from pqc_kb.schemas import (
    AtomicClaim,
    EntryFrontmatter,
    EntryStatus,
    JurisdictionCode,
    SourceRef,
    StanceType,
)
from pqc_kb.verify.grounding import (
    align_quote_span,
    classify_claim_conflicts,
    detect_claim_contradictions,
    detect_stale_entries,
    normalize_whitespace,
    verify_claims_against_snapshots,
    verify_quote_span,
)


def _make_claim(
    claim_id: str = "clm-1",
    entry_id: str = "entry-1",
    subject_entity: str = "ML-KEM",
    predicate: str = "standardized_in",
    claim_text: str = "ML-KEM is standardized in FIPS 203.",
    quote_span: str = "ML-KEM is standardized in FIPS 203.",
    r2_key: str | None = "sha256/ab/abc.txt",
    status: EntryStatus = "active",
    jurisdiction: JurisdictionCode | None = None,
    stance: StanceType | None = None,
) -> AtomicClaim:
    return AtomicClaim(
        claim_id=claim_id,
        entry_id=entry_id,
        subject_entity=subject_entity,
        predicate=predicate,
        claim_text=claim_text,
        quote_span=quote_span,
        quote_verified=False,
        source_url="https://example.com/spec",
        source_sha256="abc",
        r2_key=r2_key,
        credibility_tier="T1",
        status=status,
        as_of="2026-12-06",
        jurisdiction=jurisdiction,
        stance=stance,
    )


def _make_entry(
    entry_id: str = "entry-1",
    last_verified_at: str = "2026-12-06",
    status: EntryStatus = "active",
) -> EntryFrontmatter:
    return EntryFrontmatter(
        id=entry_id,
        title="Test Entry",
        domain="standards",
        status=status,
        credibility_tier="T1",
        credibility_score=90,
        as_of="2026-12-06",
        published_at="2026-01-01",
        last_verified_at=last_verified_at,
        sources=[SourceRef(url="https://example.com/spec")],
    )


def test_normalize_whitespace() -> None:
    assert normalize_whitespace("  hello   world\n\tfoo  ") == "hello world foo"
    assert normalize_whitespace("   \n\t  ") == ""


def test_verify_quote_span_matches_and_fails_closed() -> None:
    snapshot = "NIST FIPS 203\n\tspecifies   ML-KEM\nfor key encapsulation."
    assert verify_quote_span("FIPS 203 specifies ML-KEM", snapshot) is True
    assert verify_quote_span("FIPS 204 specifies ML-DSA", snapshot) is False
    assert verify_quote_span("", snapshot) is False
    assert verify_quote_span("   \n\t ", snapshot) is False
    assert verify_quote_span("ML-KEM", "") is False
    assert verify_quote_span("ML-KEM", "   \n ") is False


def test_verify_claims_against_snapshots(tmp_path: Path) -> None:
    snap_path = tmp_path / "sha256" / "ab" / "abc.txt"
    snap_path.parent.mkdir(parents=True, exist_ok=True)
    _ = snap_path.write_text(
        "Section 1: ML-KEM is standardized\nin FIPS 203.",
        encoding="utf-8",
    )

    claims = [
        _make_claim(claim_id="c-ok", quote_span="ML-KEM is standardized in FIPS 203."),
        _make_claim(claim_id="c-miss-quote", quote_span="Not in snapshot"),
        _make_claim(claim_id="c-no-key", r2_key=None),
        _make_claim(claim_id="c-no-file", r2_key="sha256/zz/missing.txt"),
        _make_claim(claim_id="c-traversal", r2_key="../outside.txt"),
    ]

    results = verify_claims_against_snapshots(claims, tmp_path)
    by_id = {r.claim_id: r for r in results}

    assert by_id["c-ok"].verified is True
    assert by_id["c-miss-quote"].verified is False
    assert by_id["c-no-key"].verified is False
    assert by_id["c-no-key"].reason == "missing r2_key"
    assert by_id["c-no-file"].verified is False
    assert by_id["c-traversal"].verified is False
    assert by_id["c-traversal"].reason == "invalid r2_key path"


def test_detect_claim_contradictions() -> None:
    claims = [
        _make_claim(
            claim_id="c1",
            entry_id="e1",
            subject_entity="ML-KEM-768",
            predicate="ciphertext_bytes",
            claim_text="1088 bytes",
        ),
        _make_claim(
            claim_id="c2",
            entry_id="e2",
            subject_entity="ML-KEM-768",
            predicate="ciphertext_bytes",
            claim_text="1184 bytes",
        ),
        _make_claim(
            claim_id="c3",
            entry_id="e3",
            subject_entity="ML-DSA",
            predicate="standard",
            claim_text="FIPS   204",
        ),
        _make_claim(
            claim_id="c4",
            entry_id="e4",
            subject_entity="ML-DSA",
            predicate="standard",
            claim_text="FIPS 204",
        ),
        _make_claim(
            claim_id="c5",
            entry_id="e5",
            subject_entity="ML-KEM-768",
            predicate="ciphertext_bytes",
            claim_text="9999 bytes",
            status="retracted",
        ),
    ]

    warnings = detect_claim_contradictions(claims)
    assert len(warnings) == 1
    assert warnings[0].subject_entity == "ML-KEM-768"
    assert warnings[0].predicate == "ciphertext_bytes"
    assert warnings[0].claim_ids == ["c1", "c2"]
    assert warnings[0].entry_ids == ["e1", "e2"]


def test_detect_stale_entries() -> None:
    as_of = date(2026, 12, 6)
    entries = [
        _make_entry(entry_id="fresh", last_verified_at="2026-10-01", status="active"),
        _make_entry(entry_id="boundary", last_verified_at="2026-09-07", status="active"),
        _make_entry(entry_id="stale-active", last_verified_at="2026-09-06", status="active"),
        _make_entry(
            entry_id="stale-draft",
            last_verified_at="2026-01-01T12:00:00Z",
            status="draft",
        ),
        _make_entry(entry_id="old-superseded", last_verified_at="2025-01-01", status="superseded"),
        _make_entry(entry_id="old-retracted", last_verified_at="2025-01-01", status="retracted"),
    ]

    warnings = detect_stale_entries(entries, as_of_date=as_of, max_age_days=90)
    assert [w.entry_id for w in warnings] == ["stale-active", "stale-draft"]
    assert warnings[0].age_days == 91
    assert warnings[1].status == "draft"


def test_align_quote_span_exact_fuzzy_and_fail_closed() -> None:
    snapshot = (
        "Introduction. NIST FIPS 203\n\tspecifies ML-KEM for key encapsulation "
        "in post-quantum cryptographic systems."
    )

    exact = align_quote_span(
        "FIPS 203 specifies ML-KEM for key encapsulation",
        snapshot,
        section_id="sec-1",
        page=4,
    )
    assert exact is not None
    assert exact.match_score == 100.0
    assert exact.section_id == "sec-1"
    assert exact.page == 4
    assert exact.char_start is not None
    assert exact.char_end is not None
    assert normalize_whitespace(snapshot)[exact.char_start : exact.char_end] == (
        "FIPS 203 specifies ML-KEM for key encapsulation"
    )

    # Minor punctuation variation (hyphen/comma difference) with score >= 95.0
    fuzzy = align_quote_span(
        "NIST FIPS 203 specifies ML-KEM for key encapsulation in "
        "post quantum cryptographic systems",
        snapshot,
        min_score=95.0,
    )
    assert fuzzy is not None
    assert 95.0 <= fuzzy.match_score < 100.0
    assert fuzzy.char_start is not None
    assert fuzzy.char_end is not None

    # Substantially different text fails closed (< 95.0)
    assert align_quote_span("FIPS 204 specifies ML-DSA for digital signatures", snapshot) is None
    assert align_quote_span("", snapshot) is None
    assert align_quote_span("ML-KEM", "   \n\t ") is None


def test_classify_claim_conflicts_separates_divergence_and_contradiction() -> None:
    claims = [
        # Jurisdictional stance divergence: US_NSA vs EU_BSI
        _make_claim(
            claim_id="div-1",
            entry_id="e-nsa",
            subject_entity="ML-KEM",
            predicate="hybrid_mode_policy",
            claim_text="Pure PQC without classical hybrid is preferred under CNSA 2.0.",
            jurisdiction="US_NSA",
            stance="pure_pqc",
        ),
        _make_claim(
            claim_id="div-2",
            entry_id="e-bsi",
            subject_entity="ML-KEM",
            predicate="hybrid_mode_policy",
            claim_text="Hybrid key exchange combining classical and PQC is required.",
            jurisdiction="EU_BSI",
            stance="hybrid_required",
        ),
        # True contradiction: same jurisdiction (US_NIST) with conflicting claim_text
        _make_claim(
            claim_id="con-same-1",
            entry_id="e-nist-1",
            subject_entity="ML-KEM-768",
            predicate="ciphertext_bytes",
            claim_text="1088 bytes",
            jurisdiction="US_NIST",
        ),
        _make_claim(
            claim_id="con-same-2",
            entry_id="e-nist-2",
            subject_entity="ML-KEM-768",
            predicate="ciphertext_bytes",
            claim_text="1184 bytes",
            jurisdiction="US_NIST",
        ),
        # True contradiction: missing jurisdiction on one claim
        _make_claim(
            claim_id="con-null-1",
            entry_id="e-3",
            subject_entity="ML-DSA-65",
            predicate="signature_bytes",
            claim_text="3309 bytes",
            jurisdiction="US_NIST",
        ),
        _make_claim(
            claim_id="con-null-2",
            entry_id="e-4",
            subject_entity="ML-DSA-65",
            predicate="signature_bytes",
            claim_text="2420 bytes",
            jurisdiction=None,
        ),
    ]

    contradictions, divergences = classify_claim_conflicts(claims)

    assert len(divergences) == 1
    assert divergences[0].subject_entity == "ML-KEM"
    assert divergences[0].predicate == "hybrid_mode_policy"
    assert divergences[0].jurisdictions == ["US_NSA", "EU_BSI"]
    assert divergences[0].stances == ["pure_pqc", "hybrid_required"]
    assert divergences[0].claim_ids == ["div-1", "div-2"]

    assert len(contradictions) == 2
    assert {c.subject_entity for c in contradictions} == {"ML-KEM-768", "ML-DSA-65"}


def test_multi_valued_predicates_same_entry_are_additive() -> None:
    additive_claims = [
        _make_claim(
            claim_id="mv-1",
            entry_id="rbi-2025",
            subject_entity="RBI",
            predicate="mandates",
            claim_text="RBI mandates cryptographic inventory by 2026.",
        ),
        _make_claim(
            claim_id="mv-2",
            entry_id="rbi-2025",
            subject_entity="RBI",
            predicate="mandates",
            claim_text="RBI mandates crypto-agility roadmap for critical systems.",
        ),
        # Single-valued predicate in the same entry still contradicts
        _make_claim(
            claim_id="sv-1",
            entry_id="fips-203",
            subject_entity="ML-KEM-768",
            predicate="ciphertext_bytes",
            claim_text="1088 bytes",
        ),
        _make_claim(
            claim_id="sv-2",
            entry_id="fips-203",
            subject_entity="ML-KEM-768",
            predicate="ciphertext_bytes",
            claim_text="1184 bytes",
        ),
    ]

    assert [w.subject_entity for w in detect_claim_contradictions(additive_claims)] == [
        "ML-KEM-768"
    ]
    contradictions, divergences = classify_claim_conflicts(additive_claims)
    assert [w.subject_entity for w in contradictions] == ["ML-KEM-768"]
    assert divergences == []


def test_multi_valued_predicate_cross_entry_and_jurisdictional_divergence() -> None:
    claims = [
        # Same entry, multi-valued predicate, distinct non-null jurisdictions -> StanceDivergence
        _make_claim(
            claim_id="mv-div-1",
            entry_id="eu-vs-nsa",
            subject_entity="ML-KEM",
            predicate="recommends",
            claim_text="NSA recommends pure ML-KEM.",
            jurisdiction="US_NSA",
            stance="pure_pqc",
        ),
        _make_claim(
            claim_id="mv-div-2",
            entry_id="eu-vs-nsa",
            subject_entity="ML-KEM",
            predicate="recommends",
            claim_text="BSI recommends hybrid ML-KEM.",
            jurisdiction="EU_BSI",
            stance="hybrid_required",
        ),
        # Different entries, multi-valued predicate, same jurisdiction -> ContradictionWarning
        _make_claim(
            claim_id="mv-con-1",
            entry_id="entry-a",
            subject_entity="ML-DSA",
            predicate="supports",
            claim_text="Supports pure ML-DSA.",
            jurisdiction="US_NIST",
        ),
        _make_claim(
            claim_id="mv-con-2",
            entry_id="entry-b",
            subject_entity="ML-DSA",
            predicate="supports",
            claim_text="Supports pre-hash ML-DSA only.",
            jurisdiction="US_NIST",
        ),
    ]

    contradictions, divergences = classify_claim_conflicts(claims)
    assert len(divergences) == 1
    assert divergences[0].subject_entity == "ML-KEM"
    assert divergences[0].jurisdictions == ["US_NSA", "EU_BSI"]
    assert len(contradictions) == 1
    assert contradictions[0].subject_entity == "ML-DSA"
