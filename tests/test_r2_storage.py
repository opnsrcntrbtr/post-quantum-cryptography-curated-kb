from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

from pqc_kb.storage.r2 import (
    LocalSnapshotStore,
    R2Config,
    R2SnapshotStore,
    build_r2_key,
    compute_sha256,
)


def test_compute_sha256_and_build_r2_key() -> None:
    data = b"pqc-kb-test-payload"
    digest = compute_sha256(data)
    assert len(digest) == 64
    key = build_r2_key(digest, "pdf")
    assert key == f"sha256/{digest[:2]}/{digest}.pdf"


def test_r2_config_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY"):
        monkeypatch.delenv(var, raising=False)
    assert R2Config.from_env() is None

    monkeypatch.setenv("R2_ACCOUNT_ID", "acct123")
    monkeypatch.setenv("R2_ACCESS_KEY_ID", "key123")
    monkeypatch.setenv("R2_SECRET_ACCESS_KEY", "secret123")
    cfg = R2Config.from_env()
    assert cfg is not None
    assert cfg.bucket_name == "pqc-kb-artifacts"
    assert cfg.resolved_endpoint_url == "https://acct123.r2.cloudflarestorage.com"


def test_local_snapshot_store_idempotent(tmp_path: Path) -> None:
    store = LocalSnapshotStore(tmp_path / "snapshots")
    data = b"<html>FIPS 203</html>"

    first = store.put_snapshot(data, "html", source_url="https://csrc.nist.gov/fips-203")
    assert first.uploaded is True
    assert first.already_existed is False
    assert store.exists(first.r2_key) is True

    second = store.put_snapshot(data, "html", source_url="https://csrc.nist.gov/fips-203")
    assert second.uploaded is False
    assert second.already_existed is True
    assert second.sha256 == first.sha256
    assert second.r2_key == first.r2_key


def test_r2_snapshot_store_uploads_when_missing() -> None:
    mock_client = MagicMock()
    mock_client.head_object.side_effect = ClientError(
        {"Error": {"Code": "404", "Message": "Not Found"}},
        "HeadObject",
    )
    cfg = R2Config(
        account_id="acct",
        access_key_id="ak",
        secret_access_key="sk",
    )
    store = R2SnapshotStore(cfg, s3_client=mock_client)

    res = store.put_snapshot(b"rfc-bytes", "rfc_txt", source_url="https://datatracker.ietf.org/")
    assert res.uploaded is True
    assert res.already_existed is False
    mock_client.put_object.assert_called_once()


def test_r2_snapshot_store_skips_when_already_present() -> None:
    mock_client = MagicMock()
    mock_client.head_object.return_value = {}
    cfg = R2Config(
        account_id="acct",
        access_key_id="ak",
        secret_access_key="sk",
    )
    store = R2SnapshotStore(cfg, s3_client=mock_client)

    res = store.put_snapshot(b"rfc-bytes", "rfc_txt", source_url="https://datatracker.ietf.org/")
    assert res.uploaded is False
    assert res.already_existed is True
    mock_client.put_object.assert_not_called()
