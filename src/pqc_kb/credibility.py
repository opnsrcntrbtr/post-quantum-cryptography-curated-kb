"""Credibility rubric loading and candidate scoring."""

from pathlib import Path

import yaml

from pqc_kb.schemas import CredibilityConfig, CredibilityTier


def load_credibility_config(path: Path) -> CredibilityConfig:
    """Load and validate `config/credibility.yaml`."""
    raw: object = yaml.safe_load(path.read_text(encoding="utf-8"))
    return CredibilityConfig.model_validate(raw)


def score_candidate(
    tier: CredibilityTier,
    signals: list[str],
    config: CredibilityConfig,
) -> tuple[int, bool]:
    """Score a candidate source against the credibility rubric.

    Returns `(score, qualifies)` where `score` is clamped to `[0, 100]` and
    `qualifies` is True if the tier auto-qualifies or `score >= config.min_publish_score`.
    Unknown signals are ignored.
    """
    tier_rule = config.tiers[tier]
    score = tier_rule.base_score

    for signal in signals:
        if signal in config.bonuses:
            score += config.bonuses[signal]
        elif signal in config.penalties:
            score += config.penalties[signal]

    clamped = max(0, min(100, score))
    qualifies = tier_rule.auto_qualify or clamped >= config.min_publish_score
    return clamped, qualifies
