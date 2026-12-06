"""Atomic file-based concurrency lock for mutating Ralph loop runs."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Self


class LockAcquisitionError(RuntimeError):
    """Raised when `queue/.ralph.lock` is already held by another process."""


class RalphLock:
    """Context manager managing an exclusive `queue/.ralph.lock` file."""

    def __init__(self, root: Path, mode: str) -> None:
        self.root = root
        self.mode = mode
        self.lock_path = root / "queue" / ".ralph.lock"
        self._acquired = False

    def __enter__(self) -> Self:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {
                "pid": os.getpid(),
                "mode": self.mode,
                "acquired_at": datetime.now(UTC).isoformat(),
            }
        )
        try:
            fd = os.open(
                self.lock_path,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                0o600,
            )
        except FileExistsError as exc:
            existing = self.lock_path.read_text(encoding="utf-8") if self.lock_path.exists() else ""
            raise LockAcquisitionError(
                f"Active Ralph lock already exists at {self.lock_path}: {existing}"
            ) from exc

        try:
            os.write(fd, payload.encode("utf-8"))
        finally:
            os.close(fd)
        self._acquired = True
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if self._acquired and self.lock_path.exists():
            self.lock_path.unlink(missing_ok=True)
            self._acquired = False
