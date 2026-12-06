"""Offline unit tests for LLM-assisted candidate synthesis and verification."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from pqc_kb.llm import MockLLMClient
from pqc_kb.ralph.curate import run_curate
from pqc_kb.ralph.synthesize import render_pr_markdown, synthesize_candidate
from pqc_kb.schemas import (
    AtomicClaim,
    EntryFrontmatter,
    ExtractionResult,
    OnDemandRunConfig,
    QueueItem,
    RalphState,
    SourceRef,
    SupersessionProposal,
)
from pqc_kb.storage.r2 import LocalSnapshotStore

REPO_ROOT = Path(__file__).resolve().parents[1]


def _make_item(
    item_id: str = "ietf:rfc10024",
    *,
    r2_key: str | None = None,
) -> QueueItem:
    return QueueItem(
        id=item_id,
        source_id="ietf-datatracker",
        url="https://www.rfc-editor.org/info/rfc10024",
        title="RFC 10024 Hybrid Key Exchange",
        tier="T1",
        domain="standards",
        discovered_at="2026-12-06T00:00:00Z",
        r2_key=r2_key,
    )


def _make_extraction(
    *,
    entry_id: str = "rfc-10024",
    claims: list[AtomicClaim],
    supersessions: list[SupersessionProposal] | None = None,
) -> ExtractionResult:
    return ExtractionResult(
        entry=EntryFrontmatter(
            id=entry_id,
            title="RFC 10024: PQ/T Hybrid Key Agreement for TLS 1.3",
            domain="standards",
            status="active",
            credibility_tier="T1",
            credibility_score=95,
            as_of="2026-12-06",
            published_at="2026-08-10",
            last_verified_at="2026-12-06",
            tags=["tls", "ml-kem", "hybrid"],
            sources=[SourceRef(url="https://www.rfc-editor.org/info/rfc10024", doc_type="html")],
        ),
        body_markdown="RFC 10024 defines X25519MLKEM768 for TLS 1.3.",
        claims=claims,
        supersessions=supersessions or [],
    )


def test_synthesize_candidate_verified_with_section_anchor() -> None:
    html_bytes = (
        b"<html><head><title>RFC 10024</title></head><body>"
        b'<section id="section-3"><h2>3. Key Exchange</h2>'
        b"<p>TLS 1.3 implementations MUST support X25519MLKEM768 with code point 0x11EC.</p>"
        b"</section></body></html>"
    )
    claim = AtomicClaim(
        claim_id="clm-rfc10024-1",
        entry_id="rfc-10024",
        subject_entity="X25519MLKEM768",
        predicate="tls_code_point",
        claim_text="X25519MLKEM768 uses code point 0x11EC in TLS 1.3.",
        quote_span="TLS 1.3 implementations MUST support X25519MLKEM768 with code point 0x11EC.",
        quote_verified=False,
        source_url="https://www.rfc-editor.org/info/rfc10024",
        credibility_tier="T1",
        as_of="2026-12-06",
        jurisdiction="IETF",
        stance="hybrid_required",
    )
    llm = MockLLMClient(_make_extraction(claims=[claim]).model_dump_json())

    extraction, scorecard = synthesize_candidate(_make_item(), html_bytes, "html", llm)

    assert scorecard.passed is True
    assert scorecard.claims_total == 1
    assert scorecard.claims_verified == 1
    assert scorecard.claims_failed == []
    assert scorecard.contradictions_count == 0
    assert scorecard.divergences_count == 0
    assert extraction.claims[0].quote_verified is True
    assert extraction.claims[0].quote_anchor is not None
    assert extraction.claims[0].quote_anchor.section_id == "section-3"
    assert extraction.claims[0].quote_anchor.match_score == 100.0


def test_synthesize_candidate_fail_closed_on_unverified_quote() -> None:
    rfc_bytes = (
        b"1. Introduction\n\n"
        b"This document specifies ML-KEM-768 hybrid key exchange.\n"
    )
    fabricated_claim = AtomicClaim(
        claim_id="clm-fake-1",
        entry_id="rfc-10024",
        subject_entity="ML-KEM-768",
        predicate="deprecation_date",
        claim_text="ML-KEM-768 is deprecated in 2027.",
        quote_span="ML-KEM-768 is completely deprecated in 2027 by NIST.",
        quote_verified=True,  # LLM attempted to self-certify; must be overridden fail-closed
        source_url="https://www.rfc-editor.org/info/rfc10024",
        credibility_tier="T1",
        as_of="2026-12-06",
    )
    llm = MockLLMClient(_make_extraction(claims=[fabricated_claim]).model_dump_json())

    extraction, scorecard = synthesize_candidate(_make_item(), rfc_bytes, "rfc_txt", llm)

    assert scorecard.passed is False
    assert scorecard.claims_total == 1
    assert scorecard.claims_verified == 0
    assert scorecard.claims_failed == ["clm-fake-1"]
    assert extraction.claims[0].quote_verified is False
    assert extraction.claims[0].quote_anchor is None


def test_synthesize_candidate_jurisdictional_divergence_vs_contradiction() -> None:
    html_bytes = (
        b"<html><body><section id='section-1'>"
        b"<p>BSI TR-02102-1 requires hybrid key agreement for general use.</p>"
        b"<p>NSA CNSA 2.0 mandates pure ML-KEM-1024 for NSS.</p>"
        b"</section></body></html>"
    )
    existing_nsa = AtomicClaim(
        claim_id="clm-nsa-1",
        entry_id="cnsa-2-0",
        subject_entity="ML-KEM",
        predicate="hybrid_mode_policy",
        claim_text="Pure PQC ML-KEM-1024 preferred without hybrid overhead.",
        quote_span="NSA CNSA 2.0 mandates pure ML-KEM-1024 for NSS.",
        quote_verified=True,
        source_url="https://example.com/cnsa",
        credibility_tier="T1",
        as_of="2026-12-06",
        jurisdiction="US_NSA",
        stance="pure_pqc",
    )
    new_bsi = AtomicClaim(
        claim_id="clm-bsi-1",
        entry_id="bsi-tr-02102",
        subject_entity="ML-KEM",
        predicate="hybrid_mode_policy",
        claim_text="Hybrid key agreement is required for general use.",
        quote_span="BSI TR-02102-1 requires hybrid key agreement for general use.",
        quote_verified=False,
        source_url="https://www.bsi.bund.de",
        credibility_tier="T1",
        as_of="2026-12-06",
        jurisdiction="EU_BSI",
        stance="hybrid_required",
    )
    div_json = _make_extraction(entry_id="bsi-tr-02102", claims=[new_bsi]).model_dump_json()
    llm = MockLLMClient(div_json)

    _, div_scorecard = synthesize_candidate(
        _make_item("bsi:tr02102"),
        html_bytes,
        "html",
        llm,
        existing_claims=[existing_nsa],
    )
    assert div_scorecard.passed is True
    assert div_scorecard.divergences_count == 1
    assert div_scorecard.contradictions_count == 0

    # Now test a true contradiction within the same jurisdiction (EU_BSI)
    existing_bsi_conflict = existing_nsa.model_copy(
        update={"claim_id": "clm-bsi-old", "jurisdiction": "EU_BSI"}
    )
    llm_conflict = MockLLMClient(
        _make_extraction(entry_id="bsi-tr-02102", claims=[new_bsi]).model_dump_json()
    )
    _, conflict_scorecard = synthesize_candidate(
        _make_item("bsi:tr02102"),
        html_bytes,
        "html",
        llm_conflict,
        existing_claims=[existing_bsi_conflict],
    )
    assert conflict_scorecard.passed is False
    assert conflict_scorecard.contradictions_count == 1


def test_render_pr_markdown_includes_scorecard_and_supersessions() -> None:
    claim = AtomicClaim(
        claim_id="clm-1",
        entry_id="rfc-10024",
        subject_entity="X25519MLKEM768",
        predicate="status",
        claim_text="Standardized in RFC 10024",
        quote_span="Standardized in RFC 10024",
        quote_verified=True,
        source_url="https://www.rfc-editor.org/info/rfc10024",
        credibility_tier="T1",
        as_of="2026-12-06",
    )
    proposal = SupersessionProposal(
        target_entry_id="x25519-kyber768-draft00",
        proposed_status="superseded",
        reason="Obsoleted by RFC 10024",
        evidence_claim_ids=["clm-1"],
    )
    extraction = _make_extraction(claims=[claim], supersessions=[proposal])
    llm = MockLLMClient(extraction.model_dump_json())
    verified_ext, scorecard = synthesize_candidate(
        _make_item(),
        b"<html><body><p>Standardized in RFC 10024</p></body></html>",
        "html",
        llm,
    )

    md = render_pr_markdown(verified_ext, scorecard)
    assert "### Claim Verification Scorecard" in md
    assert "**PASSED**" in md
    assert "1 / 1" in md
    assert "### Supersession Proposals" in md
    assert "x25519-kyber768-draft00" in md
    assert "Obsoleted by RFC 10024" in md


def test_run_curate_with_synthesize_flag(tmp_path: Path) -> None:
    (tmp_path / "config").mkdir(parents=True)
    _ = shutil.copy(
        REPO_ROOT / "config" / "credibility.yaml",
        tmp_path / "config" / "credibility.yaml",
    )
    (tmp_path / "queue").mkdir(parents=True)
    _ = (tmp_path / "queue" / "ralph_state.json").write_text(
        RalphState().model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )

    store = LocalSnapshotStore(tmp_path / ".cache" / "snapshots")
    snap = store.put_snapshot(
        b"<html><body><p>ML-KEM-768 is standardized in FIPS 203.</p></body></html>",
        "html",
        source_url="https://example.com/fips203",
    )
    item = _make_item("nist-pqc:fips203", r2_key=snap.r2_key)
    _ = (tmp_path / "queue" / "inbox.jsonl").write_text(
        item.model_dump_json() + "\n",
        encoding="utf-8",
    )

    claim = AtomicClaim(
        claim_id="clm-fips203-1",
        entry_id="fips-203",
        subject_entity="ML-KEM-768",
        predicate="standardization",
        claim_text="ML-KEM-768 is standardized in FIPS 203.",
        quote_span="ML-KEM-768 is standardized in FIPS 203.",
        quote_verified=False,
        source_url="https://example.com/fips203",
        credibility_tier="T1",
        as_of="2026-12-06",
    )
    llm = MockLLMClient(_make_extraction(entry_id="fips-203", claims=[claim]).model_dump_json())

    report = run_curate(
        tmp_path,
        OnDemandRunConfig(mode="curate", publish=False),
        synthesize=True,
        llm=llm,
    )
    assert report.qualified == ["nist-pqc:fips203"]
    assert report.errors == []

    staged_file = tmp_path / "queue" / "staging" / "nist-pqc:fips203.json"
    staged_data = json.loads(staged_file.read_text(encoding="utf-8"))
    assert staged_data["scorecard"]["passed"] is True
    assert staged_data["scorecard"]["claims_verified"] == 1
    assert "### Claim Verification Scorecard" in staged_data["pr_markdown"]
