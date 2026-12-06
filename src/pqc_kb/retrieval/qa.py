"""Grounded question answering over the PQC Knowledge Base."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Literal, cast

from pydantic import BaseModel, Field

from pqc_kb.retrieval.engine import RetrievalEngine, SearchHit
from pqc_kb.schemas import AtomicClaim, CredibilityTier, EntryDomain
from pqc_kb.verify.grounding import classify_claim_conflicts

if TYPE_CHECKING:
    from pqc_kb.llm.client import LLMClient

_TIER_RANK: dict[CredibilityTier, int] = {
    "T1": 4,
    "T4": 3,
    "T3": 2,
    "T2": 1,
}

_SYSTEM_PROMPT = (
    "You are a Post-Quantum Cryptography (PQC) knowledge base assistant. "
    "Answer the user's question using ONLY the provided grounded claims. "
    "Cite claim IDs inline as [claim_id] and note any jurisdictional or stance "
    "divergences when present. "
    'Return a JSON object with exact keys: {"answer": "<string>", '
    '"cited_claim_ids": ["<claim_id>", ...]}. '
    "Every ID in cited_claim_ids MUST come from the provided claims."
)


class GroundedAnswer(BaseModel):
    """Grounded QA response with claim citations and fail-closed abstention."""

    question: str
    answer: str
    abstain: bool
    abstain_reason: str | None = None
    mode: Literal["llm", "extractive", "abstained"]
    citations: list[AtomicClaim]
    divergences_noted: list[str] = Field(default_factory=list)
    model: str | None = None


def _collapse_snippet(text: str, max_len: int = 240) -> str:
    collapsed = " ".join(text.split())
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[: max_len - 3].rstrip() + "..."


def _tier_allowed(tier: CredibilityTier, min_tier: CredibilityTier | None) -> bool:
    if min_tier is None:
        return True
    return _TIER_RANK[tier] >= _TIER_RANK[min_tier]


def _collect_matching_claims(
    hits: list[SearchHit],
    all_claims: list[AtomicClaim],
    *,
    min_tier: CredibilityTier | None,
    limit: int,
) -> list[AtomicClaim]:
    """Resolve search hits to deduplicated active `AtomicClaim`s."""
    active_claims = [
        claim
        for claim in all_claims
        if claim.status == "active" and _tier_allowed(claim.credibility_tier, min_tier)
    ]
    by_entry: dict[str, list[AtomicClaim]] = {}
    for claim in active_claims:
        by_entry.setdefault(claim.entry_id, []).append(claim)

    collected: list[AtomicClaim] = []
    seen_ids: set[str] = set()

    def _add(claim: AtomicClaim) -> None:
        if claim.claim_id not in seen_ids:
            seen_ids.add(claim.claim_id)
            collected.append(claim)

    # Prefer direct claim hits first so exact claim matches lead the evidence list.
    for hit in hits:
        if hit.kind != "claim":
            continue
        for claim in by_entry.get(hit.entry_id, []):
            if _collapse_snippet(claim.claim_text) == hit.snippet or (
                hit.quote_span is not None and claim.quote_span == hit.quote_span
            ):
                _add(claim)

    # Fall back to all active claims for matched entries (e.g. entry-only hits).
    for hit in hits:
        if hit.kind != "entry":
            continue
        for claim in by_entry.get(hit.entry_id, []):
            _add(claim)

    return collected[:limit] if limit > 0 else []


def _synthesize_extractive(
    claims: list[AtomicClaim],
    divergences_noted: list[str],
) -> str:
    """Build a deterministic extractive answer weaving inline `[claim_id]` citations."""
    parts = [f"{claim.claim_text.rstrip()} [{claim.claim_id}]" for claim in claims]
    if divergences_noted:
        parts.append(
            "Divergence noted: " + "; ".join(divergences_noted)
        )
    return " ".join(parts)


def _format_llm_user_prompt(
    question: str,
    claims: list[AtomicClaim],
    divergences_noted: list[str],
) -> str:
    lines = [f"Question: {question}", "", "Grounded Claims:"]
    for claim in claims:
        meta = [
            f"subject={claim.subject_entity}",
            f"predicate={claim.predicate}",
            f"tier={claim.credibility_tier}",
        ]
        if claim.jurisdiction is not None:
            meta.append(f"jurisdiction={claim.jurisdiction}")
        if claim.stance is not None:
            meta.append(f"stance={claim.stance}")
        lines.append(f"- [{claim.claim_id}] ({', '.join(meta)}): {claim.claim_text}")
    if divergences_noted:
        lines.append("")
        lines.append("Detected Divergences:")
        for div in divergences_noted:
            lines.append(f"- {div}")
    return "\n".join(lines)


def _try_llm_synthesis(
    *,
    question: str,
    claims: list[AtomicClaim],
    divergences_noted: list[str],
    llm: LLMClient,
    model_name: str | None,
) -> GroundedAnswer | None:
    """Prompt `llm` and validate JSON + cited IDs; return `None` on any invalid output."""
    claims_by_id = {claim.claim_id: claim for claim in claims}
    user_prompt = _format_llm_user_prompt(question, claims, divergences_noted)
    try:
        raw = llm.complete_json(system_prompt=_SYSTEM_PROMPT, user_prompt=user_prompt)
        parsed = json.loads(raw)
    except Exception:
        return None

    if not isinstance(parsed, dict):
        return None
    payload = cast(dict[str, object], parsed)

    answer_raw = payload.get("answer")
    cited_raw = payload.get("cited_claim_ids")
    if not isinstance(answer_raw, str) or not answer_raw.strip():
        return None
    if not isinstance(cited_raw, list) or not cited_raw:
        return None

    cited_list = cast(list[object], cited_raw)
    cited_ids: list[str] = []
    seen: set[str] = set()
    for item in cited_list:
        if not isinstance(item, str) or item not in claims_by_id:
            return None
        if item not in seen:
            seen.add(item)
            cited_ids.append(item)

    return GroundedAnswer(
        question=question,
        answer=answer_raw.strip(),
        abstain=False,
        abstain_reason=None,
        mode="llm",
        citations=[claims_by_id[cid] for cid in cited_ids],
        divergences_noted=divergences_noted,
        model=model_name,
    )


def answer_grounded_question(
    question: str,
    *,
    root: Path,
    domain: EntryDomain | None = None,
    min_tier: CredibilityTier | None = None,
    llm: LLMClient | None = None,
    model_name: str | None = None,
    limit: int = 5,
) -> GroundedAnswer:
    """Answer a PQC question grounded in verified KB claims with fail-closed abstention."""
    engine = RetrievalEngine(root)
    search_res = engine.search(
        question,
        domain=domain,
        min_tier=min_tier,
        limit=limit,
    )
    if search_res.abstain or not search_res.results:
        return GroundedAnswer(
            question=question,
            answer="",
            abstain=True,
            abstain_reason=search_res.abstain_reason or "No matching grounded claims found.",
            mode="abstained",
            citations=[],
            divergences_noted=[],
            model=model_name,
        )

    all_claims = engine._load_claims_list()  # pyright: ignore[reportPrivateUsage]
    matched_claims = _collect_matching_claims(
        search_res.results,
        all_claims,
        min_tier=min_tier,
        limit=limit,
    )
    if not matched_claims:
        return GroundedAnswer(
            question=question,
            answer="",
            abstain=True,
            abstain_reason="No active grounded claims found for matching results.",
            mode="abstained",
            citations=[],
            divergences_noted=[],
            model=model_name,
        )

    _, divergences = classify_claim_conflicts(matched_claims)
    divergences_noted = [div.message for div in divergences]

    if llm is not None:
        llm_result = _try_llm_synthesis(
            question=question,
            claims=matched_claims,
            divergences_noted=divergences_noted,
            llm=llm,
            model_name=model_name,
        )
        if llm_result is not None:
            return llm_result

    extractive_answer = _synthesize_extractive(matched_claims, divergences_noted)
    return GroundedAnswer(
        question=question,
        answer=extractive_answer,
        abstain=False,
        abstain_reason=None,
        mode="extractive",
        citations=matched_claims,
        divergences_noted=divergences_noted,
        model=None,
    )
