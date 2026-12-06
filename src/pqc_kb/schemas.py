"""Pydantic v2 schemas for the Post-Quantum Cryptography Curated Knowledge Base."""

from typing import Literal

from pydantic import BaseModel, Field

CredibilityTier = Literal["T1", "T2", "T3", "T4"]
EntryDomain = Literal[
    "standards",
    "algorithms",
    "implementations",
    "vulnerabilities",
    "compliance",
    "migration",
]
EntryStatus = Literal["active", "draft", "superseded", "retracted"]
DocType = Literal["pdf", "html", "rfc_txt", "json", "markdown", "github_release"]
GraphRelation = Literal[
    "supersedes",
    "implements",
    "mandates",
    "breaks",
    "migrates_from",
    "references",
]
SourceAdapter = Literal[
    "rss",
    "ietf_datatracker",
    "arxiv_api",
    "github_releases",
    "nvd_cve",
    "html_watch",
]
RunMode = Literal["watch", "curate", "audit"]
JurisdictionCode = Literal[
    "US_NIST",
    "US_NSA",
    "EU_BSI",
    "EU_ANSSI",
    "EU_DORA",
    "IN_RBI",
    "IN_CERT_IN",
    "IETF",
    "GLOBAL",
]
StanceType = Literal["pure_pqc", "hybrid_required", "hybrid_permitted", "informational"]


class QuoteAnchor(BaseModel):
    """Fine-grained location and match confidence for a grounded quote span."""

    section_id: str | None = None
    page: int | None = None
    char_start: int | None = None
    char_end: int | None = None
    match_score: float = Field(default=100.0, ge=0.0, le=100.0)


class SourceRef(BaseModel):
    """Reference to a primary or secondary source backing a KB entry."""

    url: str
    sha256: str | None = None
    snapshot_status: Literal["archived", "pending"] = "pending"
    r2_key: str | None = None
    fetched_at: str | None = None
    doc_type: DocType = "html"


class EntryFrontmatter(BaseModel):
    """YAML frontmatter schema for `kb/entries/<domain>/<slug>.md`."""

    id: str
    title: str
    domain: EntryDomain
    status: EntryStatus
    credibility_tier: CredibilityTier
    credibility_score: int = Field(ge=0, le=100)
    as_of: str
    published_at: str
    last_verified_at: str
    supersedes: list[str] = Field(default_factory=list)
    superseded_by: str | None = None
    tags: list[str] = Field(default_factory=list)
    sources: list[SourceRef] = Field(min_length=1)


class AtomicClaim(BaseModel):
    """Atomic factual claim in `kb/claims.jsonl` with verbatim quote provenance."""

    claim_id: str
    entry_id: str
    subject_entity: str
    predicate: str
    claim_text: str
    quote_span: str
    quote_verified: bool = False
    source_url: str
    source_sha256: str | None = None
    r2_key: str | None = None
    credibility_tier: CredibilityTier
    status: EntryStatus = "active"
    as_of: str
    jurisdiction: JurisdictionCode | None = None
    stance: StanceType | None = None
    quote_anchor: QuoteAnchor | None = None


class GraphEdge(BaseModel):
    """Directed lineage or dependency edge in `kb/graph.json`."""

    source: str
    target: str
    relation: GraphRelation
    entry_id: str
    as_of: str


class GraphDocument(BaseModel):
    """Root container for `kb/graph.json`."""

    as_of: str
    edges: list[GraphEdge]


class SourceRegistryEntry(BaseModel):
    """Single monitored source definition in `sources/registry.yaml`."""

    id: str
    name: str
    tier: CredibilityTier
    domain: EntryDomain
    adapter: SourceAdapter
    url: str
    enabled: bool = True
    poll_cadence: Literal["daily", "weekly"] = "daily"
    notes: str = ""


class SourceRegistry(BaseModel):
    """Root schema for `sources/registry.yaml`."""

    as_of: str
    source: str
    sources: list[SourceRegistryEntry]


class TierRule(BaseModel):
    """Scoring rule for a credibility tier in `config/credibility.yaml`."""

    base_score: int = Field(ge=0, le=100)
    auto_qualify: bool
    description: str


class CredibilityConfig(BaseModel):
    """Root schema for `config/credibility.yaml`."""

    as_of: str
    source: str
    tiers: dict[CredibilityTier, TierRule]
    bonuses: dict[str, int]
    penalties: dict[str, int]
    min_publish_score: int = Field(ge=0, le=100)


class RetrievalConfig(BaseModel):
    """Root schema for `config/retrieval.yaml`."""

    as_of: str
    embedding_model: str
    embedding_dim: int
    rrf_k: int
    tier_weights: dict[CredibilityTier, float]
    abstain_threshold: float


class QueueItem(BaseModel):
    """Pending candidate item in `queue/inbox.jsonl`."""

    id: str
    source_id: str
    url: str
    title: str
    tier: CredibilityTier
    domain: EntryDomain
    discovered_at: str
    sha256: str | None = None
    r2_key: str | None = None
    priority: Literal["urgent", "normal", "watch"] = "normal"


class RalphState(BaseModel):
    """Persistent state of the Ralph curation loop in `queue/ralph_state.json`."""

    schema_version: str = "1.0"
    last_run_at: str | None = None
    last_mode: str | None = None
    processed_count: int = 0
    rejected_count: int = 0
    active_lock: str | None = None


class OnDemandRunConfig(BaseModel):
    """Validated parameters for on-demand `watch`, `curate`, or `audit` runs."""

    mode: RunMode
    source_id: str | None = None
    url: str | None = None
    domain: EntryDomain | None = None
    entry_id: str | None = None
    max_items: int = Field(default=10, ge=1, le=100)
    publish: bool = False
    dry_run: bool = False


class SupersessionProposal(BaseModel):
    """Proposed status transition for an existing KB entry."""

    target_entry_id: str
    proposed_status: EntryStatus
    reason: str
    evidence_claim_ids: list[str] = Field(default_factory=list)


class ExtractionResult(BaseModel):
    """Structured output from LLM synthesis/extraction for a KB entry."""

    entry: EntryFrontmatter
    body_markdown: str
    claims: list[AtomicClaim]
    edges: list[GraphEdge] = Field(default_factory=list)
    supersessions: list[SupersessionProposal] = Field(default_factory=list)


class StanceDivergence(BaseModel):
    """Non-contradictory divergence across distinct regulatory jurisdictions."""

    subject_entity: str
    predicate: str
    jurisdictions: list[str]
    stances: list[str]
    claim_ids: list[str]
    message: str


class VerificationScorecard(BaseModel):
    """Summary scorecard for grounding and conflict verification of a KB entry."""

    entry_id: str
    passed: bool
    claims_total: int
    claims_verified: int
    claims_failed: list[str] = Field(default_factory=list)
    contradictions_count: int = 0
    divergences_count: int = 0
    reasons: list[str] = Field(default_factory=list)
