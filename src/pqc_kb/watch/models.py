"""Pydantic models for the Phase 2 watch pipeline."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from pqc_kb.schemas import CredibilityTier, DocType, EntryDomain, QueueItem


class RawCandidate(BaseModel):
    """Normalized candidate item returned by a source watch adapter."""

    source_id: str
    url: str
    title: str
    published_at: str | None = None
    summary: str = ""
    doc_type: DocType = "html"
    tier: CredibilityTier
    domain: EntryDomain
    raw_bytes: bytes | None = None
    priority: Literal["urgent", "normal", "watch"] = "normal"


class SeenLedger(BaseModel):
    """Persistent deduplication ledger stored in `queue/seen.json`."""

    as_of: str
    urls: dict[str, str] = Field(default_factory=dict)
    hashes: dict[str, str] = Field(default_factory=dict)


class WatchReport(BaseModel):
    """Structured summary emitted by `run_watch`."""

    mode: Literal["watch"] = "watch"
    dry_run: bool
    sources_polled: int
    candidates_found: int
    new_items: list[QueueItem] = Field(default_factory=list)
    urgent_items: list[QueueItem] = Field(default_factory=list)
    skipped_duplicates: int = 0
    errors: list[str] = Field(default_factory=list)
