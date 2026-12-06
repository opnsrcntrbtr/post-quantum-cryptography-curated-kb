from __future__ import annotations

import pytest
from pydantic import ValidationError

from pqc_kb.schemas import (
    AtomicClaim,
    CredibilityConfig,
    EntryFrontmatter,
    GraphEdge,
    OnDemandRunConfig,
    QueueItem,
    RalphState,
    RetrievalConfig,
    SourceRef,
    SourceRegistry,
    SourceRegistryEntry,
    TierRule,
)


def _valid_source_ref() -> SourceRef:
    return SourceRef(
        url="https://csrc.nist.gov/pubs/fips/203/final",
        doc_type="pdf",
    )


def _valid_frontmatter_kwargs() -> dict[str, object]:
    return {
        "id": "nist-fips-203-ml-kem",
        "title": "FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism",
        "domain": "standards",
        "status": "active",
        "credibility_tier": "T1",
        "credibility_score": 90,
        "as_of": "2026-12-06",
        "published_at": "2024-08-13",
        "last_verified_at": "2026-12-06",
        "sources": [_valid_source_ref()],
    }


def test_entry_frontmatter_valid_and_defaults() -> None:
    entry = EntryFrontmatter(
        id="nist-fips-203-ml-kem",
        title="FIPS 203",
        domain="standards",
        status="active",
        credibility_tier="T1",
        credibility_score=90,
        as_of="2026-12-06",
        published_at="2024-08-13",
        last_verified_at="2026-12-06",
        sources=[_valid_source_ref()],
    )
    assert entry.supersedes == []
    assert entry.superseded_by is None
    assert entry.tags == []
    assert entry.sources[0].snapshot_status == "pending"
    assert entry.sources[0].sha256 is None


@pytest.mark.parametrize("score", [-1, 101])
def test_entry_frontmatter_score_out_of_bounds(score: int) -> None:
    kwargs = _valid_frontmatter_kwargs()
    kwargs["credibility_score"] = score
    with pytest.raises(ValidationError):
        EntryFrontmatter.model_validate(kwargs)


def test_entry_frontmatter_empty_sources_rejected() -> None:
    kwargs = _valid_frontmatter_kwargs()
    kwargs["sources"] = []
    with pytest.raises(ValidationError):
        EntryFrontmatter.model_validate(kwargs)


@pytest.mark.parametrize(
    ("field", "bad_value"),
    [
        ("domain", "quantum-magic"),
        ("credibility_tier", "T9"),
        ("status", "archived"),
    ],
)
def test_entry_frontmatter_invalid_literals(field: str, bad_value: str) -> None:
    kwargs = _valid_frontmatter_kwargs()
    kwargs[field] = bad_value
    with pytest.raises(ValidationError):
        EntryFrontmatter.model_validate(kwargs)


def test_atomic_claim_defaults_and_optional_sha256() -> None:
    claim = AtomicClaim(
        claim_id="claim-001",
        entry_id="nist-fips-203-ml-kem",
        subject_entity="ML-KEM",
        predicate="standardized_by",
        claim_text="ML-KEM is standardized in NIST FIPS 203.",
        quote_span="Module-Lattice-Based Key-Encapsulation Mechanism Standard",
        source_url="https://csrc.nist.gov/pubs/fips/203/final",
        credibility_tier="T1",
        as_of="2026-12-06",
    )
    assert claim.quote_verified is False
    assert claim.source_sha256 is None
    assert claim.r2_key is None
    assert claim.status == "active"


def test_atomic_claim_invalid_tier_rejected() -> None:
    with pytest.raises(ValidationError):
        AtomicClaim.model_validate(
            {
                "claim_id": "claim-002",
                "entry_id": "nist-fips-203-ml-kem",
                "subject_entity": "ML-KEM",
                "predicate": "standardized_by",
                "claim_text": "Invalid tier.",
                "quote_span": "quote",
                "source_url": "https://example.com",
                "credibility_tier": "T0",
                "as_of": "2026-12-06",
            }
        )


@pytest.mark.parametrize(
    "relation",
    [
        "supersedes",
        "implements",
        "mandates",
        "breaks",
        "migrates_from",
        "references",
    ],
)
def test_graph_edge_valid_relations(relation: str) -> None:
    edge = GraphEdge.model_validate(
        {
            "source": "nsa-cnsa-2-0",
            "target": "nist-fips-203-ml-kem",
            "relation": relation,
            "entry_id": "nsa-cnsa-2-0",
            "as_of": "2026-12-06",
        }
    )
    assert edge.relation == relation


def test_graph_edge_invalid_relation_rejected() -> None:
    with pytest.raises(ValidationError):
        GraphEdge.model_validate(
            {
                "source": "a",
                "target": "b",
                "relation": "invented_relation",
                "entry_id": "nist-fips-203-ml-kem",
                "as_of": "2026-12-06",
            }
        )


def test_source_registry_valid_and_invalid() -> None:
    entry = SourceRegistryEntry(
        id="nist-csrc",
        name="NIST CSRC PQC",
        tier="T1",
        domain="standards",
        adapter="html_watch",
        url="https://csrc.nist.gov/projects/post-quantum-cryptography",
    )
    registry = SourceRegistry(
        as_of="2026-12-06",
        source="pqc-kb-seed-registry-v1",
        sources=[entry],
    )
    assert registry.sources[0].enabled is True
    assert registry.sources[0].poll_cadence == "daily"

    with pytest.raises(ValidationError):
        SourceRegistryEntry.model_validate(
            {
                "id": "bad",
                "name": "Bad Adapter",
                "tier": "T1",
                "domain": "standards",
                "adapter": "ftp_scrape",
                "url": "https://example.com",
            }
        )


def test_credibility_config_valid_and_bounds() -> None:
    cfg = CredibilityConfig(
        as_of="2026-12-06",
        source="pqc-kb-rubric-v1",
        tiers={
            "T1": TierRule(base_score=90, auto_qualify=True, description="Standards"),
            "T2": TierRule(base_score=60, auto_qualify=False, description="Preprints"),
            "T3": TierRule(base_score=75, auto_qualify=True, description="OSS"),
            "T4": TierRule(base_score=80, auto_qualify=True, description="Regulators"),
        },
        bonuses={"peer_reviewed": 15},
        penalties={"unverified_preprint": -10},
        min_publish_score=70,
    )
    assert cfg.min_publish_score == 70

    with pytest.raises(ValidationError):
        TierRule(base_score=105, auto_qualify=True, description="Too high")

    with pytest.raises(ValidationError):
        CredibilityConfig.model_validate(
            {
                "as_of": "2026-12-06",
                "source": "pqc-kb-rubric-v1",
                "tiers": {},
                "bonuses": {},
                "penalties": {},
                "min_publish_score": -5,
            }
        )


def test_retrieval_config_valid_and_invalid() -> None:
    cfg = RetrievalConfig(
        as_of="2026-12-06",
        embedding_model="BAAI/bge-small-en-v1.5",
        embedding_dim=384,
        rrf_k=60,
        tier_weights={"T1": 1.3, "T2": 1.0, "T3": 1.15, "T4": 1.2},
        abstain_threshold=0.35,
    )
    assert cfg.embedding_dim == 384

    with pytest.raises(ValidationError):
        RetrievalConfig.model_validate(
            {
                "as_of": "2026-12-06",
                "embedding_model": "BAAI/bge-small-en-v1.5",
                "embedding_dim": 384,
                "rrf_k": 60,
                "tier_weights": {"T9": 1.0},
                "abstain_threshold": 0.35,
            }
        )


def test_queue_item_valid_and_invalid() -> None:
    item = QueueItem(
        id="q-001",
        source_id="nist-csrc",
        url="https://csrc.nist.gov/pubs/fips/203/final",
        title="FIPS 203",
        tier="T1",
        domain="standards",
        discovered_at="2026-12-06T00:00:00Z",
    )
    assert item.priority == "normal"
    assert item.sha256 is None

    with pytest.raises(ValidationError):
        QueueItem.model_validate(
            {
                "id": "q-002",
                "source_id": "nist-csrc",
                "url": "https://example.com",
                "title": "Bad priority",
                "tier": "T1",
                "domain": "standards",
                "discovered_at": "2026-12-06T00:00:00Z",
                "priority": "critical",
            }
        )


def test_ralph_state_defaults() -> None:
    state = RalphState()
    assert state.schema_version == "1.0"
    assert state.last_run_at is None
    assert state.last_mode is None
    assert state.processed_count == 0
    assert state.rejected_count == 0
    assert state.active_lock is None


@pytest.mark.parametrize("mode", ["watch", "curate", "audit"])
def test_on_demand_run_config_valid_modes_and_bounds(mode: str) -> None:
    cfg = OnDemandRunConfig.model_validate({"mode": mode, "max_items": 1})
    assert cfg.max_items == 1
    assert cfg.publish is False
    assert cfg.dry_run is False

    cfg_max = OnDemandRunConfig.model_validate({"mode": mode, "max_items": 100})
    assert cfg_max.max_items == 100


@pytest.mark.parametrize("bad_max", [0, 101])
def test_on_demand_run_config_max_items_out_of_bounds(bad_max: int) -> None:
    with pytest.raises(ValidationError):
        OnDemandRunConfig(mode="watch", max_items=bad_max)


def test_on_demand_run_config_invalid_mode_rejected() -> None:
    with pytest.raises(ValidationError):
        OnDemandRunConfig.model_validate({"mode": "deploy"})
