from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from pqc_kb.cli import app
from pqc_kb.schemas import OnDemandRunConfig
from pqc_kb.watch.models import WatchReport

REPO_ROOT = Path(__file__).resolve().parent.parent
runner = CliRunner()


def test_cli_validate_succeeds() -> None:
    result = runner.invoke(app, ["validate", "--root", str(REPO_ROOT)])
    assert result.exit_code == 0, result.output


def test_cli_info_succeeds() -> None:
    result = runner.invoke(app, ["info", "--root", str(REPO_ROOT)])
    assert result.exit_code == 0, result.output
    assert result.output.strip() != ""


def test_cli_run_watch_dry_run_succeeds(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    def fake_run_watch(root: Path, config: OnDemandRunConfig) -> WatchReport:
        assert root == REPO_ROOT
        assert config.source_id == "nist-csrc"
        assert config.max_items == 5
        assert config.dry_run is True
        return WatchReport(
            dry_run=True,
            sources_polled=1,
            candidates_found=0,
            new_items=[],
            urgent_items=[],
            skipped_duplicates=0,
            errors=[],
        )

    monkeypatch.setattr("pqc_kb.cli.run_watch", fake_run_watch)
    json_out = tmp_path / "report.json"
    result = runner.invoke(
        app,
        [
            "run",
            "watch",
            "--root",
            str(REPO_ROOT),
            "--dry-run",
            "--source",
            "nist-csrc",
            "--max-items",
            "5",
            "--json-out",
            str(json_out),
        ],
    )
    assert result.exit_code == 0, result.output
    assert "watch" in result.output.lower()
    assert "nist-csrc" in result.output
    assert json_out.exists()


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
