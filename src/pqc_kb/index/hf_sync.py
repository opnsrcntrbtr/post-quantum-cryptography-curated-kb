"""Sync Parquet exports and curated KB artifacts to Hugging Face Datasets."""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, Field


class HFSyncResult(BaseModel):
    """Summary of a Hugging Face Datasets backup/sync operation."""

    repo_id: str
    files_uploaded: list[str] = Field(default_factory=list)
    dry_run: bool
    commit_url: str | None = None


def _collect_sync_files(parquet_dir: Path, kb_dir: Path) -> list[tuple[Path, str]]:
    files: list[tuple[Path, str]] = []

    if parquet_dir.exists():
        for parquet_path in sorted(parquet_dir.glob("*.parquet")):
            files.append((parquet_path, f"data/{parquet_path.name}"))

    claims_path = kb_dir / "claims.jsonl"
    if claims_path.exists():
        files.append((claims_path, "kb/claims.jsonl"))

    graph_path = kb_dir / "graph.json"
    if graph_path.exists():
        files.append((graph_path, "kb/graph.json"))

    entries_dir = kb_dir / "entries"
    if entries_dir.exists():
        for entry_path in sorted(entries_dir.rglob("*.md")):
            rel = entry_path.relative_to(entries_dir).as_posix()
            files.append((entry_path, f"kb/entries/{rel}"))

    return files


def sync_to_huggingface(
    parquet_dir: Path,
    kb_dir: Path,
    *,
    repo_id: str | None = None,
    token: str | None = None,
    dry_run: bool = False,
) -> HFSyncResult:
    """Upload Parquet exports and KB files to a Hugging Face Dataset repository."""
    resolved_repo = repo_id or os.environ.get("HF_DATASET_REPO") or ""
    if not resolved_repo.strip():
        raise ValueError(
            "Hugging Face dataset repo_id is required (pass --repo or set HF_DATASET_REPO)."
        )

    files = _collect_sync_files(parquet_dir, kb_dir)
    dest_paths = [dest for _, dest in files]

    if dry_run:
        return HFSyncResult(
            repo_id=resolved_repo,
            files_uploaded=dest_paths,
            dry_run=True,
            commit_url=None,
        )

    resolved_token = token or os.environ.get("HF_TOKEN") or ""
    if not resolved_token.strip():
        raise ValueError(
            "Hugging Face token is required for upload (pass token or set HF_TOKEN)."
        )

    from huggingface_hub import CommitOperationAdd, HfApi

    api = HfApi(token=resolved_token)
    api.create_repo(repo_id=resolved_repo, repo_type="dataset", exist_ok=True)

    if not files:
        return HFSyncResult(
            repo_id=resolved_repo,
            files_uploaded=[],
            dry_run=False,
            commit_url=None,
        )

    operations = [
        CommitOperationAdd(path_in_repo=dest, path_or_fileobj=str(src))
        for src, dest in files
    ]
    commit_info = api.create_commit(
        repo_id=resolved_repo,
        repo_type="dataset",
        operations=operations,
        commit_message="Sync PQC-KB Parquet and curated KB snapshot",
    )
    commit_url = getattr(commit_info, "commit_url", None)
    return HFSyncResult(
        repo_id=resolved_repo,
        files_uploaded=dest_paths,
        dry_run=False,
        commit_url=str(commit_url) if commit_url is not None else None,
    )
