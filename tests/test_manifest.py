from __future__ import annotations

import hashlib
from pathlib import Path

from pqc_kb.verify import (
    build_kb_manifest,
    verify_kb_manifest,
    write_kb_manifest,
)


def _create_sample_repo(root: Path) -> None:
    (root / "kb" / "entries" / "standards").mkdir(parents=True)
    (root / "kb" / "entries" / "standards" / "fips-203.md").write_text(
        "# FIPS 203\nML-KEM standard.\n",
        encoding="utf-8",
    )
    (root / "kb" / "claims.jsonl").write_text(
        '{"claim_id": "c1", "claim_text": "ML-KEM-768"}\n',
        encoding="utf-8",
    )
    (root / "kb" / "graph.json").write_text('{"edges": []}\n', encoding="utf-8")
    (root / "config").mkdir(parents=True)
    (root / "config" / "credibility.yaml").write_text("min_publish_score: 50\n", encoding="utf-8")
    (root / "sources").mkdir(parents=True)
    (root / "sources" / "registry.yaml").write_text("sources: []\n", encoding="utf-8")


def test_build_kb_manifest_is_deterministic_and_excludes_manifest_file(tmp_path: Path) -> None:
    _create_sample_repo(tmp_path)
    (tmp_path / "kb" / "manifest.json").write_text("stale", encoding="utf-8")

    m1 = build_kb_manifest(tmp_path)
    m2 = build_kb_manifest(tmp_path)

    paths = [entry.path for entry in m1.files]
    assert paths == [
        "config/credibility.yaml",
        "kb/claims.jsonl",
        "kb/entries/standards/fips-203.md",
        "kb/graph.json",
        "sources/registry.yaml",
    ]
    assert "kb/manifest.json" not in paths
    assert m1.file_count == 5
    assert m1.root_sha256 == m2.root_sha256

    expected_payload = "\n".join(f"{entry.path}:{entry.sha256}" for entry in m1.files)
    expected_root = hashlib.sha256(expected_payload.encode("utf-8")).hexdigest()
    assert m1.root_sha256 == expected_root


def test_write_and_verify_kb_manifest_passes(tmp_path: Path) -> None:
    _create_sample_repo(tmp_path)
    written = write_kb_manifest(tmp_path)
    assert (tmp_path / "kb" / "manifest.json").is_file()

    result = verify_kb_manifest(tmp_path)
    assert result.ok is True
    assert result.expected_root_sha256 == written.root_sha256
    assert result.actual_root_sha256 == written.root_sha256
    assert result.mismatched_files == []
    assert result.missing_files == []
    assert result.extra_files == []


def test_verify_kb_manifest_missing_manifest_returns_false(tmp_path: Path) -> None:
    _create_sample_repo(tmp_path)
    result = verify_kb_manifest(tmp_path)
    assert result.ok is False
    assert result.expected_root_sha256 == ""
    assert result.missing_files == ["kb/manifest.json"]


def test_verify_kb_manifest_detects_modified_missing_and_extra_files(tmp_path: Path) -> None:
    _create_sample_repo(tmp_path)
    write_kb_manifest(tmp_path)

    # Modify a tracked file
    (tmp_path / "kb" / "claims.jsonl").write_text('{"tampered": true}\n', encoding="utf-8")
    mod_result = verify_kb_manifest(tmp_path)
    assert mod_result.ok is False
    assert mod_result.mismatched_files == ["kb/claims.jsonl"]
    assert mod_result.missing_files == []
    assert mod_result.extra_files == []

    # Restore and delete a tracked file
    write_kb_manifest(tmp_path)
    (tmp_path / "sources" / "registry.yaml").unlink()
    miss_result = verify_kb_manifest(tmp_path)
    assert miss_result.ok is False
    assert miss_result.missing_files == ["sources/registry.yaml"]

    # Add an extra tracked file
    (tmp_path / "sources" / "registry.yaml").write_text("sources: []\n", encoding="utf-8")
    write_kb_manifest(tmp_path)
    (tmp_path / "kb" / "entries" / "standards" / "extra.md").write_text("extra\n", encoding="utf-8")
    extra_result = verify_kb_manifest(tmp_path)
    assert extra_result.ok is False
    assert extra_result.extra_files == ["kb/entries/standards/extra.md"]
