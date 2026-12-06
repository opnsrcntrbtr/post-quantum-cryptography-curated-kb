from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pqc_kb.cli import app
from pqc_kb.ralph.audit import AuditReport
from pqc_kb.ralph.curate import CurateReport
from pqc_kb.retrieval.engine import SyncResult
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


def test_cli_query_succeeds() -> None:
    result = runner.invoke(
        app,
        [
            "query",
            "ML-KEM",
            "--domain",
            "standards",
            "--min-tier",
            "T1",
            "--limit",
            "5",
            "--root",
            str(REPO_ROOT),
        ],
    )
    assert result.exit_code == 0, result.output
    assert "ML-KEM" in result.output


def test_cli_verify_succeeds() -> None:
    result = runner.invoke(
        app,
        ["verify", "FIPS 203 standardizes ML-KEM", "--root", str(REPO_ROOT)],
    )
    assert result.exit_code == 0, result.output
    assert "Verdict:" in result.output


def test_cli_lineage_succeeds() -> None:
    result = runner.invoke(
        app,
        ["lineage", "nist-fips-203", "--depth", "2", "--root", str(REPO_ROOT)],
    )
    assert result.exit_code == 0, result.output
    assert "nist-fips-203" in result.output


def test_cli_sync_mocked(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def fake_sync(
        dest_dir: Path,
        *,
        repo: str = "opnsrcntrbtr/post-quantum-cryptography-curated-kb",
    ) -> SyncResult:
        assert dest_dir == tmp_path / "idx"
        return SyncResult(
            repo=repo,
            tag="v0.1.0",
            downloaded=True,
            dest_path=str(dest_dir / "pqc_kb.sqlite"),
            message="Downloaded index",
        )

    monkeypatch.setattr("pqc_kb.cli.sync_from_github_release", fake_sync)
    result = runner.invoke(
        app,
        ["sync", "--dest", str(tmp_path / "idx")],
    )
    assert result.exit_code == 0, result.output
    assert "downloaded" in result.output
    assert "v0.1.0" in result.output


def test_cli_run_curate_synthesize_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    sentinel_llm = object()
    monkeypatch.setattr("pqc_kb.llm.client.build_llm_client_from_env", lambda: sentinel_llm)

    def fake_run_curate(
        root: Path,
        config: OnDemandRunConfig,
        synthesize: bool = False,
        llm: object = None,
    ) -> CurateReport:
        assert root == REPO_ROOT
        assert config.mode == "curate"
        assert synthesize is True
        assert llm is sentinel_llm
        return CurateReport(
            dry_run=True,
            branch_mode=True,
            processed=0,
            qualified=[],
            rejected=[],
            skipped=0,
            errors=[],
        )

    monkeypatch.setattr("pqc_kb.cli.run_curate", fake_run_curate)
    result = runner.invoke(
        app,
        ["run", "curate", "--dry-run", "--synthesize", "--root", str(REPO_ROOT)],
    )
    assert result.exit_code == 0, result.output
    assert "Curate complete:" in result.output


def test_cli_cbom_analyze_succeeds(tmp_path: Path) -> None:
    cbom_file = tmp_path / "sample.cdx.json"
    cbom_file.write_text(
        json.dumps(
            {
                "bomFormat": "CycloneDX",
                "specVersion": "1.6",
                "components": [
                    {
                        "type": "cryptographic-asset",
                        "name": "RSA-2048",
                        "cryptoProperties": {
                            "assetType": "algorithm",
                            "algorithmProperties": {"primitive": "pke"},
                        },
                    },
                    {
                        "type": "cryptographic-asset",
                        "name": "X25519MLKEM768",
                        "cryptoProperties": {
                            "assetType": "algorithm",
                            "algorithmProperties": {"primitive": "kem"},
                        },
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    json_out = tmp_path / "cbom-report.json"
    result = runner.invoke(
        app,
        [
            "cbom",
            "analyze",
            str(cbom_file),
            "--profile",
            "nist_ir_8547",
            "--json-out",
            str(json_out),
            "--root",
            str(REPO_ROOT),
        ],
    )
    assert result.exit_code == 0, result.output
    assert "CBOM Readiness (nist_ir_8547): score=50/100" in result.output
    assert "RSA-2048" in result.output
    assert "X25519MLKEM768" in result.output
    assert json_out.exists()
    written = json.loads(json_out.read_text(encoding="utf-8"))
    assert written["readiness_score"] == 50
    assert written["total_crypto_assets"] == 2


def test_cli_cbom_analyze_invalid_profile_or_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.json"
    bad_profile = runner.invoke(
        app,
        ["cbom", "analyze", str(missing), "--profile", "invalid_profile"],
    )
    assert bad_profile.exit_code == 2

    missing_file = runner.invoke(
        app,
        ["cbom", "analyze", str(missing), "--root", str(REPO_ROOT)],
    )
    assert missing_file.exit_code == 2


def test_cli_run_audit_includes_divergences(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run_audit(root: Path, config: OnDemandRunConfig) -> AuditReport:
        assert root == REPO_ROOT
        assert config.mode == "audit"
        return AuditReport(
            dry_run=True,
            entries_checked=2,
            stale_entries=[],
            contradictions=[],
            divergences=[],
            unverified_claim_ids=[],
        )

    monkeypatch.setattr("pqc_kb.cli.run_audit", fake_run_audit)
    result = runner.invoke(app, ["run", "audit", "--dry-run", "--root", str(REPO_ROOT)])
    assert result.exit_code == 0, result.output
    assert "divergences=0" in result.output


def test_cli_manifest_build_and_verify(tmp_path: Path) -> None:
    (tmp_path / "kb" / "entries" / "standards").mkdir(parents=True)
    (tmp_path / "kb" / "entries" / "standards" / "fips.md").write_text("# FIPS\n", encoding="utf-8")

    missing_res = runner.invoke(app, ["manifest", "verify", "--root", str(tmp_path)])
    assert missing_res.exit_code == 1
    assert "FAILED" in missing_res.output

    build_res = runner.invoke(app, ["manifest", "build", "--root", str(tmp_path)])
    assert build_res.exit_code == 0, build_res.output
    assert "Manifest written:" in build_res.output
    assert (tmp_path / "kb" / "manifest.json").is_file()

    verify_res = runner.invoke(app, ["manifest", "verify", "--root", str(tmp_path)])
    assert verify_res.exit_code == 0, verify_res.output
    assert "PASSED" in verify_res.output

    # Tamper with file and ensure exit code 1
    (tmp_path / "kb" / "entries" / "standards" / "fips.md").write_text("tamper\n", encoding="utf-8")
    tamper_res = runner.invoke(app, ["manifest", "verify", "--root", str(tmp_path)])
    assert tamper_res.exit_code == 1
    assert "FAILED" in tamper_res.output


def test_cli_scan_repo_and_tls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo_dir = tmp_path / "sample_repo"
    repo_dir.mkdir()
    (repo_dir / "app.py").write_text(
        "ALGO = 'RSA-2048'\nKEM = 'X25519MLKEM768'\n",
        encoding="utf-8",
    )
    cbom_out = tmp_path / "out" / "repo.cdx.json"

    repo_res = runner.invoke(
        app,
        [
            "scan",
            "repo",
            str(repo_dir),
            "--profile",
            "nist_ir_8547",
            "--cbom-out",
            str(cbom_out),
            "--root",
            str(REPO_ROOT),
        ],
    )
    assert repo_res.exit_code == 0, repo_res.output
    assert "CBOM Readiness (nist_ir_8547): score=50/100" in repo_res.output
    assert "findings=2" in repo_res.output
    assert cbom_out.is_file()
    written = json.loads(cbom_out.read_text(encoding="utf-8"))
    assert written["bomFormat"] == "CycloneDX"
    assert written["specVersion"] == "1.6"

    def fake_scan_tls(host: str, port: int = 443) -> dict[str, object]:
        assert host == "example.com"
        assert port == 8443
        return {
            "bomFormat": "CycloneDX",
            "specVersion": "1.6",
            "components": [
                {
                    "type": "cryptographic-asset",
                    "name": "X25519MLKEM768",
                    "cryptoProperties": {
                        "assetType": "algorithm",
                        "algorithmProperties": {"primitive": "kem"},
                    },
                }
            ],
        }

    monkeypatch.setattr("pqc_kb.cli.scan_tls_to_cbom", fake_scan_tls)
    tls_res = runner.invoke(
        app,
        [
            "scan",
            "tls",
            "example.com",
            "--port",
            "8443",
            "--profile",
            "nist_ir_8547",
            "--root",
            str(REPO_ROOT),
        ],
    )
    assert tls_res.exit_code == 0, tls_res.output
    assert "CBOM Readiness (nist_ir_8547): score=100/100" in tls_res.output
    assert "findings=1" in tls_res.output


def test_cli_ask_grounded_and_abstention() -> None:
    hit_res = runner.invoke(
        app,
        [
            "ask",
            "What does FIPS 203 standardize?",
            "--domain",
            "standards",
            "--root",
            str(REPO_ROOT),
        ],
    )
    assert hit_res.exit_code == 0, hit_res.output
    assert "Citations (" in hit_res.output
    assert "ML-KEM" in hit_res.output

    abstain_res = runner.invoke(
        app,
        ["ask", "xylophone banana unicorns", "--root", str(REPO_ROOT)],
    )
    assert abstain_res.exit_code == 0, abstain_res.output
    assert "Abstained:" in abstain_res.output

    bad_domain = runner.invoke(
        app,
        ["ask", "ML-KEM", "--domain", "not-a-domain", "--root", str(REPO_ROOT)],
    )
    assert bad_domain.exit_code == 2


def test_cli_scan_repo_sarif_out_and_fail_on_gate(tmp_path: Path) -> None:
    repo_dir = tmp_path / "vuln_repo"
    repo_dir.mkdir()
    (repo_dir / "legacy.py").write_text("ALG = 'RSA-2048'\nHASH = 'SHA-1'\n", encoding="utf-8")

    sarif_out = tmp_path / "out" / "pqc-cbom.sarif"
    gated = runner.invoke(
        app,
        [
            "scan",
            "repo",
            str(repo_dir),
            "--profile",
            "nist_ir_8547",
            "--sarif-out",
            str(sarif_out),
            "--fail-on",
            "critical",
            "--root",
            str(REPO_ROOT),
        ],
    )
    assert gated.exit_code == 1, gated.output
    assert "CI gate failed" in gated.output
    assert sarif_out.is_file()
    sarif_doc = json.loads(sarif_out.read_text(encoding="utf-8"))
    assert sarif_doc["version"] == "2.1.0"
    assert len(sarif_doc["runs"][0]["results"]) >= 1

    not_gated = runner.invoke(
        app,
        [
            "scan",
            "repo",
            str(repo_dir),
            "--fail-on",
            "none",
            "--root",
            str(REPO_ROOT),
        ],
    )
    assert not_gated.exit_code == 0, not_gated.output

    bad_fail_on = runner.invoke(
        app,
        ["scan", "repo", str(repo_dir), "--fail-on", "bogus", "--root", str(REPO_ROOT)],
    )
    assert bad_fail_on.exit_code == 2


def test_cli_roadmap_directory_and_cbom_file(tmp_path: Path) -> None:
    repo_dir = tmp_path / "app_repo"
    repo_dir.mkdir()
    (repo_dir / "crypto.py").write_text(
        "TLS_SIG = 'RSA-2048'\nKEX = 'X25519MLKEM768'\n",
        encoding="utf-8",
    )
    md_out = tmp_path / "docs" / "roadmap.md"

    dir_res = runner.invoke(
        app,
        [
            "roadmap",
            str(repo_dir),
            "--profile",
            "nist_ir_8547",
            "--md-out",
            str(md_out),
            "--root",
            str(REPO_ROOT),
        ],
    )
    assert dir_res.exit_code == 0, dir_res.output
    assert "2026-2035" in dir_res.output or "Migration Roadmap" in dir_res.output
    assert md_out.is_file()
    assert "RSA-2048" in md_out.read_text(encoding="utf-8")

    cbom_file = tmp_path / "cbom.json"
    cbom_file.write_text(
        json.dumps(
            {
                "bomFormat": "CycloneDX",
                "specVersion": "1.6",
                "components": [
                    {
                        "type": "cryptographic-asset",
                        "name": "ECDSA-P256",
                        "cryptoProperties": {"assetType": "algorithm"},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    file_res = runner.invoke(
        app,
        [
            "roadmap",
            str(cbom_file),
            "--profile",
            "nsa_cnsa_2_0",
            "--root",
            str(REPO_ROOT),
        ],
    )
    assert file_res.exit_code == 0, file_res.output
    assert "ECDSA-P256" in file_res.output
