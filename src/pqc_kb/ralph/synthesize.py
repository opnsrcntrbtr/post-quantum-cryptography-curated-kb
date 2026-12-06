"""LLM-assisted candidate synthesis with fail-closed quote grounding and conflict checks."""

from __future__ import annotations

import json

from pqc_kb.llm import LLMClient
from pqc_kb.parsers import ParsedDocument, parse_snapshot
from pqc_kb.schemas import (
    AtomicClaim,
    DocType,
    ExtractionResult,
    QueueItem,
    QuoteAnchor,
    VerificationScorecard,
)
from pqc_kb.verify.grounding import align_quote_span, classify_claim_conflicts


def _build_prompts(item: QueueItem, parsed: ParsedDocument) -> tuple[str, str]:
    schema_json = json.dumps(ExtractionResult.model_json_schema(), indent=2)
    system_prompt = (
        "You are a Post-Quantum Cryptography knowledge base curator.\n"
        "Extract a structured KB entry, atomic claims, graph edges, and any supersession "
        "proposals from the provided source document.\n"
        "Respond ONLY with valid JSON matching this JSON Schema:\n"
        f"{schema_json}\n\n"
        "Rules:\n"
        "- Every claim's `quote_span` MUST be a verbatim substring copied from the source text.\n"
        "- Set `quote_verified` to false (verification is performed deterministically).\n"
        "- Include `jurisdiction` and `stance` when a claim states a regional mandate or policy.\n"
    )
    section_summary = "\n".join(
        f"- [{sec.anchor}] {sec.heading}" + (f" (p.{sec.page})" if sec.page else "")
        for sec in parsed.sections[:30]
    )
    user_prompt = (
        f"QueueItem:\n"
        f"  id: {item.id}\n"
        f"  source_id: {item.source_id}\n"
        f"  url: {item.url}\n"
        f"  title: {item.title}\n"
        f"  tier: {item.tier}\n"
        f"  domain: {item.domain}\n"
        f"  discovered_at: {item.discovered_at}\n"
        f"  sha256: {item.sha256}\n"
        f"  r2_key: {item.r2_key}\n\n"
        f"Parsed Title: {parsed.title}\n"
        f"Sections:\n{section_summary or '(none)'}\n\n"
        f"Full Text:\n{parsed.full_text}\n"
    )
    return system_prompt, user_prompt


def _verify_claim_against_document(
    claim: AtomicClaim,
    parsed: ParsedDocument,
) -> QuoteAnchor | None:
    anchor = align_quote_span(claim.quote_span, parsed.full_text)
    if anchor is None:
        return None

    for sec in parsed.sections:
        sec_anchor = align_quote_span(
            claim.quote_span,
            sec.text,
            section_id=sec.anchor,
            page=sec.page,
        )
        if sec_anchor is not None:
            return anchor.model_copy(
                update={
                    "section_id": sec.anchor,
                    "page": sec.page,
                }
            )
    return anchor


def synthesize_candidate(
    item: QueueItem,
    snapshot_bytes: bytes,
    doc_type: DocType,
    llm: LLMClient,
    *,
    existing_claims: list[AtomicClaim] | None = None,
) -> tuple[ExtractionResult, VerificationScorecard]:
    """Parse snapshot, invoke LLM for structured extraction, and run fail-closed verification."""
    parsed = parse_snapshot(snapshot_bytes, doc_type)
    system_prompt, user_prompt = _build_prompts(item, parsed)
    raw_json = llm.complete_json(system_prompt=system_prompt, user_prompt=user_prompt)
    extraction = ExtractionResult.model_validate_json(raw_json)

    verified_claims: list[AtomicClaim] = []
    claims_failed: list[str] = []
    for claim in extraction.claims:
        anchor = _verify_claim_against_document(claim, parsed)
        if anchor is not None:
            verified_claims.append(
                claim.model_copy(update={"quote_verified": True, "quote_anchor": anchor})
            )
        else:
            verified_claims.append(
                claim.model_copy(update={"quote_verified": False, "quote_anchor": None})
            )
            claims_failed.append(claim.claim_id)

    verified_extraction = extraction.model_copy(update={"claims": verified_claims})

    combined_claims = list(existing_claims or []) + list(verified_extraction.claims)
    contradictions, divergences = classify_claim_conflicts(combined_claims)
    contradictions_count = len(contradictions)
    divergences_count = len(divergences)

    claims_total = len(verified_extraction.claims)
    claims_verified = claims_total - len(claims_failed)
    passed = len(claims_failed) == 0 and contradictions_count == 0 and claims_total > 0

    reasons: list[str] = []
    if claims_total == 0:
        reasons.append("No claims extracted.")
    if claims_failed:
        reasons.append(f"Unverified quote_span for claims: {', '.join(claims_failed)}")
    for contradiction in contradictions:
        reasons.append(contradiction.message)
    for divergence in divergences:
        reasons.append(f"[jurisdictional divergence] {divergence.message}")

    scorecard = VerificationScorecard(
        entry_id=verified_extraction.entry.id,
        passed=passed,
        claims_total=claims_total,
        claims_verified=claims_verified,
        claims_failed=claims_failed,
        contradictions_count=contradictions_count,
        divergences_count=divergences_count,
        reasons=reasons,
    )
    return verified_extraction, scorecard


def render_pr_markdown(
    extraction: ExtractionResult,
    scorecard: VerificationScorecard,
) -> str:
    """Format Claim Verification Scorecard and Supersession Proposals for PR bodies."""
    gate_badge = "PASSED" if scorecard.passed else "FAILED"
    failed_display = ", ".join(scorecard.claims_failed) if scorecard.claims_failed else "None"

    lines = [
        f"## PQC-KB Curation: {extraction.entry.title} (`{extraction.entry.id}`)",
        "",
        f"- **Domain**: `{extraction.entry.domain}`",
        f"- **Credibility**: `{extraction.entry.credibility_tier}` "
        f"({extraction.entry.credibility_score}/100)",
        f"- **Entry Status**: `{extraction.entry.status}`",
        "",
        "### Claim Verification Scorecard",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| Gate Status | **{gate_badge}** |",
        f"| Claims Verified | {scorecard.claims_verified} / {scorecard.claims_total} |",
        f"| Failed Claims | {failed_display} |",
        f"| Contradictions | {scorecard.contradictions_count} |",
        f"| Jurisdictional Divergences | {scorecard.divergences_count} |",
    ]

    if scorecard.reasons:
        lines.extend(["", "#### Verification Notes", ""])
        for reason in scorecard.reasons:
            lines.append(f"- {reason}")

    lines.extend(["", "### Supersession Proposals", ""])
    if extraction.supersessions:
        lines.extend(
            [
                "| Target Entry | Proposed Status | Reason | Evidence Claims |",
                "| :--- | :--- | :--- | :--- |",
            ]
        )
        for prop in extraction.supersessions:
            evidence = ", ".join(prop.evidence_claim_ids) if prop.evidence_claim_ids else "—"
            lines.append(
                f"| `{prop.target_entry_id}` | `{prop.proposed_status}` | "
                f"{prop.reason} | {evidence} |"
            )
    else:
        lines.append("None.")

    return "\n".join(lines) + "\n"
