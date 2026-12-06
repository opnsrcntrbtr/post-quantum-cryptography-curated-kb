from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "setup_cloud_storage.sh"


def test_setup_cloud_storage_script_syntax_and_help() -> None:
    assert SCRIPT_PATH.exists()

    syntax = subprocess.run(
        ["bash", "-n", str(SCRIPT_PATH)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert syntax.returncode == 0, syntax.stderr

    help_run = subprocess.run(
        ["bash", str(SCRIPT_PATH), "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert help_run.returncode == 0, help_run.stderr
    assert "--check" in help_run.stdout
    assert "R2_ACCESS_KEY_ID" in help_run.stdout or "gh secret set" in help_run.stdout
