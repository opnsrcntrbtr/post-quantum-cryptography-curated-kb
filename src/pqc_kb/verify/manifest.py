"""Deterministic cryptographic manifest generation and verification for the PQC KB."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel


class ManifestFileEntry(BaseModel):
    """Single file entry in the KB integrity manifest."""

    path: str
    sha256: str
    size_bytes: int


class KBManifest(BaseModel):
    """Cryptographic integrity manifest covering KB entries, claims, graph, and configs."""

    schema_version: str = "1.0"
    as_of: str
    root_sha256: str
    file_count: int
    files: list[ManifestFileEntry]


class ManifestVerifyResult(BaseModel):
    """Result of verifying the repository files against `kb/manifest.json`."""

    ok: bool
    expected_root_sha256: str
    actual_root_sha256: str
    mismatched_files: list[str]
    missing_files: list[str]
    extra_files: list[str]


def _collect_manifest_paths(root: Path) -> list[Path]:
    """Collect sorted, deduplicated file paths covered by the KB manifest."""
    candidates: list[Path] = []

    entries_dir = root / "kb" / "entries"
    if entries_dir.is_dir():
        candidates.extend(p for p in entries_dir.rglob("*.md") if p.is_file())

    for single_rel in ("kb/claims.jsonl", "kb/graph.json", "sources/registry.yaml"):
        candidate = root / single_rel
        if candidate.is_file():
            candidates.append(candidate)

    config_dir = root / "config"
    if config_dir.is_dir():
        candidates.extend(p for p in config_dir.glob("*.yaml") if p.is_file())

    seen: dict[str, Path] = {}
    for path in candidates:
        rel_posix = path.relative_to(root).as_posix()
        if rel_posix == "kb/manifest.json":
            continue
        seen[rel_posix] = path

    return [seen[key] for key in sorted(seen)]


def build_kb_manifest(root: Path) -> KBManifest:
    """Deterministically hash KB, config, and source registry files under `root`."""
    files: list[ManifestFileEntry] = []
    for file_path in _collect_manifest_paths(root):
        data = file_path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        files.append(
            ManifestFileEntry(
                path=file_path.relative_to(root).as_posix(),
                sha256=digest,
                size_bytes=len(data),
            )
        )

    root_payload = "\n".join(f"{entry.path}:{entry.sha256}" for entry in files)
    root_sha256 = hashlib.sha256(root_payload.encode("utf-8")).hexdigest()
    as_of = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    return KBManifest(
        schema_version="1.0",
        as_of=as_of,
        root_sha256=root_sha256,
        file_count=len(files),
        files=files,
    )


def write_kb_manifest(root: Path) -> KBManifest:
    """Build and write `kb/manifest.json` under `root`."""
    manifest = build_kb_manifest(root)
    manifest_path = root / "kb" / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(manifest.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return manifest


def verify_kb_manifest(root: Path) -> ManifestVerifyResult:
    """Verify current files under `root` against `kb/manifest.json` (fail-closed)."""
    actual = build_kb_manifest(root)
    manifest_path = root / "kb" / "manifest.json"

    if not manifest_path.is_file():
        return ManifestVerifyResult(
            ok=False,
            expected_root_sha256="",
            actual_root_sha256=actual.root_sha256,
            mismatched_files=[],
            missing_files=["kb/manifest.json"],
            extra_files=[],
        )

    try:
        expected = KBManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ManifestVerifyResult(
            ok=False,
            expected_root_sha256="",
            actual_root_sha256=actual.root_sha256,
            mismatched_files=["kb/manifest.json"],
            missing_files=[],
            extra_files=[],
        )

    expected_map = {entry.path: entry.sha256 for entry in expected.files}
    actual_map = {entry.path: entry.sha256 for entry in actual.files}

    missing_files = sorted(path for path in expected_map if path not in actual_map)
    extra_files = sorted(path for path in actual_map if path not in expected_map)
    mismatched_files = sorted(
        path
        for path in expected_map
        if path in actual_map and expected_map[path] != actual_map[path]
    )

    ok = (
        expected.root_sha256 == actual.root_sha256
        and not mismatched_files
        and not missing_files
        and not extra_files
    )

    return ManifestVerifyResult(
        ok=ok,
        expected_root_sha256=expected.root_sha256,
        actual_root_sha256=actual.root_sha256,
        mismatched_files=mismatched_files,
        missing_files=missing_files,
        extra_files=extra_files,
    )
