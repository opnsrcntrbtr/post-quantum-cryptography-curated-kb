from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from pqc_kb.cli import app

REPO_ROOT = Path(__file__).resolve().parent.parent
runner = CliRunner()


def test_cli_validate_succeeds() -> None:
    result = runner.invoke(app, ["validate", "--root", str(REPO_ROOT)])
    assert result.exit_code == 0, result.output


def test_cli_info_succeeds() -> None:
    result = runner.invoke(app, ["info", "--root", str(REPO_ROOT)])
    assert result.exit_code == 0, result.output
    assert result.output.strip() != ""


def test_cli_run_watch_dry_run_succeeds() -> None:
    result = runner.invoke(
        app,
        [
            "run",
            "watch",
            "--dry-run",
            "--source",
            "nist-csrc",
            "--max-items",
            "5",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "watch" in result.output.lower()
    assert "nist-csrc" in result.output


def test_cli_run_invalid_mode_rejected() -> None:
    result = runner.invoke(app, ["run", "invalid-mode"])
    assert result.exit_code != 0


def test_cli_run_invalid_max_items_rejected() -> None:
    result_low = runner.invoke(app, ["run", "watch", "--max-items", "0"])
    assert result_low.exit_code != 0

    result_high = runner.invoke(app, ["run", "watch", "--max-items", "101"])
    assert result_high.exit_code != 0


def test_cli_run_unknown_flag_rejected() -> None:
    result = runner.invoke(app, ["run", "watch", "--nonexistent-flag"])
    assert result.exit_code != 0
