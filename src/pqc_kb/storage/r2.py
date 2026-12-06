"""Cloudflare R2 (S3-compatible) and local fallback snapshot archivers."""

from __future__ import annotations

import hashlib
import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol, cast

import boto3
from botocore.exceptions import ClientError
from pydantic import BaseModel

from pqc_kb.schemas import DocType


class S3ClientProtocol(Protocol):
    """Minimal S3 client surface required by `R2SnapshotStore`."""

    def head_object(self, *, Bucket: str, Key: str) -> object: ...

    def put_object(
        self,
        *,
        Bucket: str,
        Key: str,
        Body: bytes,
        ContentType: str,
        Metadata: dict[str, str],
    ) -> object: ...

_DOC_TYPE_EXT: dict[DocType, str] = {
    "pdf": "pdf",
    "html": "html",
    "rfc_txt": "txt",
    "json": "json",
    "markdown": "md",
    "github_release": "json",
}

_DOC_TYPE_CONTENT_TYPE: dict[DocType, str] = {
    "pdf": "application/pdf",
    "html": "text/html; charset=utf-8",
    "rfc_txt": "text/plain; charset=utf-8",
    "json": "application/json",
    "markdown": "text/markdown; charset=utf-8",
    "github_release": "application/json",
}


class SnapshotResult(BaseModel):
    """Metadata returned after archiving (or deduplicating) a raw source snapshot."""

    sha256: str
    r2_key: str
    size_bytes: int
    doc_type: DocType
    fetched_at: str
    uploaded: bool
    already_existed: bool


def compute_sha256(data: bytes) -> str:
    """Compute lowercase hexadecimal SHA-256 digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def build_r2_key(sha256: str, doc_type: DocType) -> str:
    """Build content-addressed R2 object key `sha256/<prefix>/<digest>.<ext>`."""
    ext = _DOC_TYPE_EXT[doc_type]
    return f"sha256/{sha256[:2]}/{sha256}.{ext}"


class SnapshotStore(Protocol):
    """Protocol implemented by R2 and local snapshot stores."""

    def exists(self, r2_key: str) -> bool:
        """Return True if the content-addressed snapshot already exists."""
        ...

    def put_snapshot(
        self,
        data: bytes,
        doc_type: DocType,
        *,
        source_url: str,
    ) -> SnapshotResult:
        """Archive raw bytes idempotently and return snapshot metadata."""
        ...


class R2Config(BaseModel):
    """Configuration for Cloudflare R2 S3-compatible snapshot storage."""

    account_id: str
    access_key_id: str
    secret_access_key: str
    bucket_name: str = "pqc-kb-artifacts"
    endpoint_url: str | None = None

    @property
    def resolved_endpoint_url(self) -> str:
        """Return explicit endpoint URL or derive Cloudflare R2 endpoint from account_id."""
        if self.endpoint_url:
            return self.endpoint_url
        return f"https://{self.account_id}.r2.cloudflarestorage.com"

    @classmethod
    def from_env(cls) -> R2Config | None:
        """Load R2Config from environment variables; return None if unconfigured."""
        account_id = os.environ.get("R2_ACCOUNT_ID", "").strip()
        access_key_id = os.environ.get("R2_ACCESS_KEY_ID", "").strip()
        secret_access_key = os.environ.get("R2_SECRET_ACCESS_KEY", "").strip()
        if not account_id or not access_key_id or not secret_access_key:
            return None
        bucket_name = os.environ.get("R2_BUCKET_NAME", "pqc-kb-artifacts").strip()
        endpoint_url = os.environ.get("R2_ENDPOINT_URL", "").strip() or None
        return cls(
            account_id=account_id,
            access_key_id=access_key_id,
            secret_access_key=secret_access_key,
            bucket_name=bucket_name or "pqc-kb-artifacts",
            endpoint_url=endpoint_url,
        )


class R2SnapshotStore:
    """Content-addressed Cloudflare R2 snapshot store using the S3 API."""

    def __init__(
        self,
        config: R2Config,
        *,
        s3_client: S3ClientProtocol | None = None,
    ) -> None:
        self.config = config
        if s3_client is not None:
            self._client: S3ClientProtocol = s3_client
        else:
            client_factory = cast(Callable[..., S3ClientProtocol], boto3.client)
            self._client = client_factory(
                "s3",
                endpoint_url=config.resolved_endpoint_url,
                aws_access_key_id=config.access_key_id,
                aws_secret_access_key=config.secret_access_key,
                region_name="auto",
            )

    def exists(self, r2_key: str) -> bool:
        """Check whether `r2_key` is already present in the R2 bucket."""
        try:
            self._client.head_object(Bucket=self.config.bucket_name, Key=r2_key)
            return True
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise

    def put_snapshot(
        self,
        data: bytes,
        doc_type: DocType,
        *,
        source_url: str,
    ) -> SnapshotResult:
        """Upload raw bytes to R2 if not already present by SHA-256 key."""
        digest = compute_sha256(data)
        key = build_r2_key(digest, doc_type)
        fetched_at = datetime.now(UTC).isoformat()

        if self.exists(key):
            return SnapshotResult(
                sha256=digest,
                r2_key=key,
                size_bytes=len(data),
                doc_type=doc_type,
                fetched_at=fetched_at,
                uploaded=False,
                already_existed=True,
            )

        self._client.put_object(
            Bucket=self.config.bucket_name,
            Key=key,
            Body=data,
            ContentType=_DOC_TYPE_CONTENT_TYPE[doc_type],
            Metadata={
                "source-url": source_url[:1024],
                "sha256": digest,
                "doc-type": doc_type,
            },
        )
        return SnapshotResult(
            sha256=digest,
            r2_key=key,
            size_bytes=len(data),
            doc_type=doc_type,
            fetched_at=fetched_at,
            uploaded=True,
            already_existed=False,
        )


class LocalSnapshotStore:
    """Local filesystem content-addressed snapshot store for offline/staging runs."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir

    def exists(self, r2_key: str) -> bool:
        """Check whether `r2_key` exists under `base_dir`."""
        return (self.base_dir / r2_key).exists()

    def put_snapshot(
        self,
        data: bytes,
        doc_type: DocType,
        *,
        source_url: str,
    ) -> SnapshotResult:
        """Write raw bytes to `base_dir / r2_key` if not already present."""
        _ = source_url  # kept for SnapshotStore protocol parity
        digest = compute_sha256(data)
        key = build_r2_key(digest, doc_type)
        fetched_at = datetime.now(UTC).isoformat()
        target = self.base_dir / key

        if target.exists():
            return SnapshotResult(
                sha256=digest,
                r2_key=key,
                size_bytes=len(data),
                doc_type=doc_type,
                fetched_at=fetched_at,
                uploaded=False,
                already_existed=True,
            )

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return SnapshotResult(
            sha256=digest,
            r2_key=key,
            size_bytes=len(data),
            doc_type=doc_type,
            fetched_at=fetched_at,
            uploaded=True,
            already_existed=False,
        )
