from __future__ import annotations

import pytest

from pqc_kb.credibility import score_candidate
from pqc_kb.schemas import CredibilityConfig, TierRule


@pytest.fixture
def credibility_config() -> CredibilityConfig:
    return CredibilityConfig(
        as_of="2026-12-06",
        source="pqc-kb-rubric-v1",
        tiers={
            "T1": TierRule(
                base_score=90,
                auto_qualify=True,
                description="Official standards bodies and national cyber agencies",
            ),
            "T2": TierRule(
                base_score=60,
                auto_qualify=False,
                description="Academic preprints and independent research",
            ),
            "T3": TierRule(
                base_score=75,
                auto_qualify=True,
                description="Reference OSS implementations and vendor advisories",
            ),
            "T4": TierRule(
                base_score=80,
                auto_qualify=True,
                description="Regulatory mandates and compliance frameworks",
            ),
        },
        bonuses={
            "peer_reviewed": 15,
            "cryptanalysis_on_standard": 20,
            "cited_by_t1": 15,
            "reproducible_poc": 10,
        },
        penalties={
            "unverified_preprint": -10,
            "vendor_marketing": -20,
            "stale_draft": -15,
        },
        min_publish_score=70,
    )


def test_t1_auto_qualifies_even_with_penalties(
    credibility_config: CredibilityConfig,
) -> None:
    score, qualifies = score_candidate("T1", [], credibility_config)
    assert score == 90
    assert qualifies is True

    penalized_score, penalized_qualifies = score_candidate(
        "T1",
        ["vendor_marketing", "stale_draft"],
        credibility_config,
    )
    assert penalized_score == 55
    assert penalized_qualifies is True


def test_t2_without_bonuses_fails_min_publish_score(
    credibility_config: CredibilityConfig,
) -> None:
    score, qualifies = score_candidate("T2", [], credibility_config)
    assert score == 60
    assert qualifies is False


def test_t2_with_bonuses_qualifies(
    credibility_config: CredibilityConfig,
) -> None:
    score, qualifies = score_candidate("T2", ["peer_reviewed"], credibility_config)
    assert score == 75
    assert qualifies is True


def test_score_clamped_at_100(
    credibility_config: CredibilityConfig,
) -> None:
    score, qualifies = score_candidate(
        "T1",
        ["peer_reviewed", "cryptanalysis_on_standard", "cited_by_t1"],
        credibility_config,
    )
    assert score == 100
    assert qualifies is True


def test_score_clamped_at_0(
    credibility_config: CredibilityConfig,
) -> None:
    score, qualifies = score_candidate(
        "T2",
        [
            "vendor_marketing",
            "vendor_marketing",
            "stale_draft",
            "unverified_preprint",
        ],
        credibility_config,
    )
    assert score == 0
    assert qualifies is False


def test_unknown_signal_ignored(
    credibility_config: CredibilityConfig,
) -> None:
    score, qualifies = score_candidate(
        "T2",
        ["unknown_signal_xyz", "peer_reviewed"],
        credibility_config,
    )
    assert score == 75
    assert qualifies is True
