from __future__ import annotations

import shutil
from pathlib import Path

from pqc_kb.loader import load_claims, load_entry, load_graph, validate_repo
from pqc_kb.ralph.apply import apply_extraction_to_kb
from pqc_kb.ralph.synthesize import render_pr_markdown
from pqc_kb.schemas import (
    AtomicClaim,
    EntryFrontmatter,
    ExtractionResult,
    GraphDocument,
    GraphEdge,
    QuoteAnchor,
    SourceRef,
    VerificationScorecard,
)
from pqc_kb.verify.manifest import verify_kb_manifest, write_kb_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_SHA256 = "a" * 64
SAMPLE_R2_KEY = f"sha256/aa/{SAMPLE_SHA256}.html"


def _init_temp_repo(root: Path) -> None:
    shutil.copytree(REPO_ROOT / "config", root / "config")
    shutil.copytree(REPO_ROOT / "sources", root / "sources")
    (root / "queue").mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / "queue" / "ralph_state.json", root / "queue" / "ralph_state.json")

    (root / "kb" / "entries" / "standards").mkdir(parents=True, exist_ok=True)
    (root / "kb" / "claims.jsonl").write_text("", encoding="utf-8")
    (root / "kb" / "graph.json").write_text(
        GraphDocument(as_of="2026-12-06", edges=[]).model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    write_kb_manifest(root)


def _sample_extraction() -> ExtractionResult:
    entry = EntryFrontmatter(
        id="ietf-draft-ml-kem-tls",
        title="IETF ML-KEM in TLS 1.3",
        domain="standards",
        status="active",
        credibility_tier="T1",
        credibility_score=92,
        as_of="2026-12-06",
        published_at="2026-11-01",
        last_verified_at="2026-12-06",
        supersedes=[],
        superseded_by=None,
        tags=["ietf", "tls-1.3", "ml-kem"],
        sources=[
            SourceRef(
                url="https://datatracker.ietf.org/doc/draft-ietf-tls-ecdhe-mlkem/",
                sha256=SAMPLE_SHA256,
                snapshot_status="archived",
                r2_key=SAMPLE_R2_KEY,
                fetched_at="2026-12-06T00:00:00Z",
                doc_type="html",
            )
        ],
    )
    claims = [
        AtomicClaim(
            claim_id="clm-tls-mlkem-001",
            entry_id="ietf-draft-ml-kem-tls",
            subject_entity="X25519MLKEM768",
            predicate="is_hybrid_group_for",
            claim_text="X25519MLKEM768 combines X25519 and ML-KEM-768 for TLS 1.3 key exchange.",
            quote_span="X25519MLKEM768 combines X25519 and ML-KEM-768",
            quote_verified=True,
            source_url="https://datatracker.ietf.org/doc/draft-ietf-tls-ecdhe-mlkem/",
            source_sha256=SAMPLE_SHA256,
            r2_key=SAMPLE_R2_KEY,
            credibility_tier="T1",
            status="active",
            as_of="2026-12-06",
            jurisdiction="IETF",
            stance="hybrid_permitted",
            quote_anchor=QuoteAnchor(section_id="sec-1", char_start=0, char_end=44),
        ),
        AtomicClaim(
            claim_id="clm-tls-mlkem-002",
            entry_id="ietf-draft-ml-kem-tls",
            subject_entity="ML-KEM-768",
            predicate="has_security_category",
            claim_text="ML-KEM-768 targets NIST security category 3.",
            quote_span="ML-KEM-768 targets NIST security category 3.",
            quote_verified=True,
            source_url="https://datatracker.ietf.org/doc/draft-ietf-tls-ecdhe-mlkem/",
            source_sha256=SAMPLE_SHA256,
            r2_key=SAMPLE_R2_KEY,
            credibility_tier="T1",
            status="active",
            as_of="2026-12-06",
            jurisdiction="IETF",
            stance="hybrid_permitted",
            quote_anchor=QuoteAnchor(section_id="sec-2", char_start=10, char_end=54),
        ),
    ]
    edges = [
        GraphEdge(
            source="ietf-draft-ml-kem-tls",
            target="nist-fips-203-ml-kem",
            relation="references",
            entry_id="ietf-draft-ml-kem-tls",
            as_of="2026-12-06",
        )
    ]
    return ExtractionResult(
        entry=entry,
        body_markdown="# IETF ML-KEM in TLS 1.3\n\n## Summary\n\nHybrid key exchange.\n",
        claims=claims,
        edges=edges,
        supersessions=[],
    )


def _passing_scorecard(entry_id: str = "ietf-draft-ml-kem-tls") -> VerificationScorecard:
    return VerificationScorecard(
        entry_id=entry_id,
        passed=True,
        claims_total=2,
        claims_verified=2,
        claims_failed=[],
        contradictions_count=0,
        divergences_count=0,
        reasons=[],
    )


def _failing_scorecard(entry_id: str = "ietf-draft-ml-kem-tls") -> VerificationScorecard:
    return VerificationScorecard(
        entry_id=entry_id,
        passed=False,
        claims_total=2,
        claims_verified=1,
        claims_failed=["clm-tls-mlkem-002"],
        contradictions_count=0,
        divergences_count=0,
        reasons=["Unverified quote_span for claims: clm-tls-mlkem-002"],
    )


def test_apply_extraction_to_kb_writes_dedupes_and_verifies(tmp_path: Path) -> None:
    _init_temp_repo(tmp_path)
    extraction = _sample_extraction()
    scorecard = _passing_scorecard()

    result = apply_extraction_to_kb(tmp_path, extraction, scorecard, dry_run=False)

    assert result.scorecard_passed is True
    assert result.dry_run is False
    assert result.entry_id == "ietf-draft-ml-kem-tls"
    assert result.entry_path == "kb/entries/standards/ietf-draft-ml-kem-tls.md"
    assert result.claims_added == 2
    assert result.edges_added == 1
    assert result.manifest_root_sha256 is not None
    assert result.pr_markdown == render_pr_markdown(extraction, scorecard)

    entry_file = tmp_path / result.entry_path
    assert entry_file.is_file()
    parsed = load_entry(entry_file)
    assert parsed.frontmatter.id == "ietf-draft-ml-kem-tls"
    assert "Hybrid key exchange." in parsed.body

    claims = load_claims(tmp_path / "kb" / "claims.jsonl")
    assert [c.claim_id for c in claims] == ["clm-tls-mlkem-001", "clm-tls-mlkem-002"]

    graph = load_graph(tmp_path / "kb" / "graph.json")
    assert len(graph.edges) == 1
    assert graph.edges[0].target == "nist-fips-203-ml-kem"

    validation = validate_repo(tmp_path)
    assert validation.ok is True, validation.errors

    manifest_check = verify_kb_manifest(tmp_path)
    assert manifest_check.ok is True
    assert manifest_check.actual_root_sha256 == result.manifest_root_sha256

    # Re-applying the same extraction deduplicates claims and edges.
    second = apply_extraction_to_kb(tmp_path, extraction, scorecard, dry_run=False)
    assert second.claims_added == 0
    assert second.edges_added == 0
    assert len(load_claims(tmp_path / "kb" / "claims.jsonl")) == 2
    assert len(load_graph(tmp_path / "kb" / "graph.json").edges) == 1
    assert verify_kb_manifest(tmp_path).ok is True


def test_apply_extraction_to_kb_dry_run_makes_zero_writes(tmp_path: Path) -> None:
    _init_temp_repo(tmp_path)
    extraction = _sample_extraction()
    scorecard = _passing_scorecard()

    claims_before = (tmp_path / "kb" / "claims.jsonl").read_text(encoding="utf-8")
    graph_before = (tmp_path / "kb" / "graph.json").read_text(encoding="utf-8")
    manifest_before = (tmp_path / "kb" / "manifest.json").read_text(encoding="utf-8")

    result = apply_extraction_to_kb(tmp_path, extraction, scorecard, dry_run=True)

    assert result.scorecard_passed is True
    assert result.dry_run is True
    assert result.claims_added == 0
    assert result.edges_added == 0
    assert result.manifest_root_sha256 is None
    assert result.pr_markdown == render_pr_markdown(extraction, scorecard)

    assert not (tmp_path / result.entry_path).exists()
    assert (tmp_path / "kb" / "claims.jsonl").read_text(encoding="utf-8") == claims_before
    assert (tmp_path / "kb" / "graph.json").read_text(encoding="utf-8") == graph_before
    assert (tmp_path / "kb" / "manifest.json").read_text(encoding="utf-8") == manifest_before


def test_apply_extraction_to_kb_fail_closed_when_scorecard_fails(tmp_path: Path) -> None:
    _init_temp_repo(tmp_path)
    extraction = _sample_extraction()
    scorecard = _failing_scorecard()

    claims_before = (tmp_path / "kb" / "claims.jsonl").read_text(encoding="utf-8")
    graph_before = (tmp_path / "kb" / "graph.json").read_text(encoding="utf-8")
    manifest_before = (tmp_path / "kb" / "manifest.json").read_text(encoding="utf-8")

    result = apply_extraction_to_kb(tmp_path, extraction, scorecard, dry_run=False)

    assert result.scorecard_passed is False
    assert result.dry_run is False
    assert result.claims_added == 0
    assert result.edges_added == 0
    assert result.manifest_root_sha256 is None
    assert "FAILED" in result.pr_markdown

    assert not (tmp_path / result.entry_path).exists()
    assert (tmp_path / "kb" / "claims.jsonl").read_text(encoding="utf-8") == claims_before
    assert (tmp_path / "kb" / "graph.json").read_text(encoding="utf-8") == graph_before
    assert (tmp_path / "kb" / "manifest.json").read_text(encoding="utf-8") == manifest_before
