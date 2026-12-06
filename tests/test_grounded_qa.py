"""Offline unit and integration tests for grounded question answering."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from pqc_kb.llm.client import MockLLMClient
from pqc_kb.retrieval.qa import GroundedAnswer, answer_grounded_question

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_extractive_hit_includes_inline_citations() -> None:
    res = answer_grounded_question(
        "FIPS 203 ML-KEM key encapsulation",
        root=REPO_ROOT,
        limit=5,
    )
    assert isinstance(res, GroundedAnswer)
    assert res.abstain is False
    assert res.abstain_reason is None
    assert res.mode == "extractive"
    assert res.model is None
    assert len(res.citations) >= 1
    for claim in res.citations:
        assert f"[{claim.claim_id}]" in res.answer


def test_abstain_on_unknown_topic() -> None:
    res = answer_grounded_question(
        "xyzzynonexistentquantumtoasterbanana12345",
        root=REPO_ROOT,
        limit=5,
    )
    assert res.abstain is True
    assert res.mode == "abstained"
    assert res.citations == []
    assert res.abstain_reason is not None and res.abstain_reason != ""


def test_divergence_callout_for_hybrid_policy() -> None:
    res = answer_grounded_question(
        "PQC Key Establishment hybrid policy",
        root=REPO_ROOT,
        limit=5,
    )
    assert res.abstain is False
    assert res.mode == "extractive"
    assert len(res.divergences_noted) >= 1
    assert any("PQC Key Establishment" in msg for msg in res.divergences_noted)
    assert "Divergence noted:" in res.answer
    cited_ids = {c.claim_id for c in res.citations}
    assert "clm-bsianssi-003" in cited_ids
    assert "clm-cnsa20-004" in cited_ids


def test_mock_llm_verified_citations() -> None:
    baseline = answer_grounded_question(
        "FIPS 203 ML-KEM key encapsulation",
        root=REPO_ROOT,
        limit=5,
    )
    assert len(baseline.citations) >= 1
    target_id = baseline.citations[0].claim_id

    mock_llm = MockLLMClient(
        json.dumps(
            {
                "answer": f"ML-KEM is standardized in FIPS 203 [{target_id}].",
                "cited_claim_ids": [target_id],
            }
        )
    )
    res = answer_grounded_question(
        "FIPS 203 ML-KEM key encapsulation",
        root=REPO_ROOT,
        llm=mock_llm,
        model_name="mock-qwen-3",
        limit=5,
    )
    assert res.abstain is False
    assert res.mode == "llm"
    assert res.model == "mock-qwen-3"
    assert len(mock_llm.calls) == 1
    assert [c.claim_id for c in res.citations] == [target_id]
    assert target_id in res.answer


def test_mock_llm_hallucinated_citation_falls_back_to_extractive() -> None:
    mock_llm = MockLLMClient(
        json.dumps(
            {
                "answer": "ML-KEM is standardized [clm-hallucinated-999].",
                "cited_claim_ids": ["clm-hallucinated-999"],
            }
        )
    )
    res = answer_grounded_question(
        "FIPS 203 ML-KEM key encapsulation",
        root=REPO_ROOT,
        llm=mock_llm,
        model_name="mock-qwen-3",
        limit=5,
    )
    assert res.abstain is False
    assert res.mode == "extractive"
    assert res.model is None
    assert len(res.citations) >= 1
    assert all(c.claim_id != "clm-hallucinated-999" for c in res.citations)
    assert f"[{res.citations[0].claim_id}]" in res.answer


def test_mock_llm_malformed_json_falls_back_to_extractive() -> None:
    mock_llm = MockLLMClient("{not valid json")
    res = answer_grounded_question(
        "FIPS 203 ML-KEM key encapsulation",
        root=REPO_ROOT,
        llm=mock_llm,
        model_name="mock-qwen-3",
        limit=5,
    )
    assert res.abstain is False
    assert res.mode == "extractive"
    assert res.model is None
    assert len(res.citations) >= 1


def test_qa_module_has_no_runtime_tenacity_dependency() -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; "
                "import pqc_kb.retrieval.qa; "
                "assert 'tenacity' not in sys.modules; "
                "assert 'pqc_kb.llm.client' not in sys.modules"
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
