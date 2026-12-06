from __future__ import annotations

import json
from pathlib import Path

import pytest

from pqc_kb import mcp_server
from pqc_kb.ralph.audit import AuditReport
from pqc_kb.retrieval.engine import SyncResult
from pqc_kb.schemas import OnDemandRunConfig
from pqc_kb.watch.models import WatchReport

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_mcp_server_name() -> None:
    assert mcp_server.mcp.name == "pqc-kb"


def test_search_pqc_kb_returns_results(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PQC_KB_ROOT", str(REPO_ROOT))
    payload = mcp_server.search_pqc_kb("ML-KEM", domain="standards", min_tier="T1", limit=5)
    assert payload["query"] == "ML-KEM"
    from typing import cast

    results = payload["results"]
    assert isinstance(results, list)
    assert len(cast(list[object], results)) >= 1


def test_search_pqc_kb_invalid_domain_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PQC_KB_ROOT", str(REPO_ROOT))
    with pytest.raises(ValueError, match="Invalid domain"):
        mcp_server.search_pqc_kb("ML-KEM", domain="invalid-domain")


def test_get_entry_found_and_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PQC_KB_ROOT", str(REPO_ROOT))
    found = mcp_server.get_entry("nist-fips-203-ml-kem")
    assert "error" not in found

    missing = mcp_server.get_entry("does-not-exist-xyz")
    assert "error" in missing
    assert missing["entry_id"] == "does-not-exist-xyz"


def test_verify_claim_returns_verdict(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PQC_KB_ROOT", str(REPO_ROOT))
    payload = mcp_server.verify_claim("FIPS 203 standardizes ML-KEM")
    assert payload["claim_text"] == "FIPS 203 standardizes ML-KEM"
    assert payload["verdict"] in {
        "supported",
        "contradicted",
        "divergent",
        "insufficient_evidence",
    }


def test_trace_lineage_returns_graph(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PQC_KB_ROOT", str(REPO_ROOT))
    payload = mcp_server.trace_lineage("nist-fips-203-ml-kem", max_depth=2)
    assert payload["entity"] == "nist-fips-203-ml-kem"
    assert payload["depth"] == 2
    assert isinstance(payload["nodes"], list)
    assert isinstance(payload["edges"], list)


def test_sync_kb_delegates_to_sync_from_github_release(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("PQC_KB_ROOT", str(tmp_path))

    def fake_sync(
        dest_dir: Path,
        *,
        repo: str = "opnsrcntrbtr/post-quantum-cryptography-curated-kb",
    ) -> SyncResult:
        assert dest_dir == tmp_path / ".cache" / "index"
        return SyncResult(
            repo=repo,
            tag="v0.1.0",
            downloaded=True,
            dest_path=str(dest_dir / "pqc_kb.sqlite"),
            message="Synced index",
        )

    monkeypatch.setattr(mcp_server, "sync_from_github_release", fake_sync)
    payload = mcp_server.sync_kb()
    assert payload["downloaded"] is True
    assert payload["tag"] == "v0.1.0"


def test_trigger_watch_enforces_max_items_and_no_publish(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PQC_KB_ROOT", str(REPO_ROOT))

    with pytest.raises(ValueError, match="max_items"):
        mcp_server.trigger_watch(max_items=0)

    with pytest.raises(ValueError, match="max_items"):
        mcp_server.trigger_watch(max_items=11)

    def fake_run_watch(root: Path, config: OnDemandRunConfig) -> WatchReport:
        assert root == REPO_ROOT
        assert config.mode == "watch"
        assert config.max_items == 3
        assert config.publish is False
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

    monkeypatch.setattr(mcp_server, "run_watch", fake_run_watch)
    payload = mcp_server.trigger_watch(source_id="nist-csrc", max_items=3, dry_run=True)
    assert payload["dry_run"] is True
    assert payload["sources_polled"] == 1


def test_trigger_audit_never_publishes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PQC_KB_ROOT", str(REPO_ROOT))

    def fake_run_audit(root: Path, config: OnDemandRunConfig) -> AuditReport:
        assert root == REPO_ROOT
        assert config.mode == "audit"
        assert config.entry_id == "nist-fips-203"
        assert config.publish is False
        assert config.dry_run is True
        return AuditReport(
            dry_run=True,
            entries_checked=1,
            stale_entries=[],
            contradictions=[],
            unverified_claim_ids=[],
        )

    monkeypatch.setattr(mcp_server, "run_audit", fake_run_audit)
    payload = mcp_server.trigger_audit(entry_id="nist-fips-203", dry_run=True)
    assert payload["dry_run"] is True
    assert payload["entries_checked"] == 1


def test_analyze_cbom_mcp_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PQC_KB_ROOT", str(REPO_ROOT))
    cbom_json = json.dumps(
        {
            "bomFormat": "CycloneDX",
            "specVersion": "1.6",
            "components": [
                {
                    "type": "cryptographic-asset",
                    "name": "RSA-2048",
                    "cryptoProperties": {"assetType": "algorithm"},
                },
                {
                    "type": "cryptographic-asset",
                    "name": "AES-256-GCM",
                    "cryptoProperties": {"assetType": "algorithm"},
                },
            ],
        }
    )
    report = mcp_server.analyze_cbom(cbom_json, profile="nist_ir_8547")
    assert report["profile"] == "nist_ir_8547"
    assert report["total_crypto_assets"] == 2
    assert report["readiness_score"] == 50

    with pytest.raises(ValueError, match="Invalid profile"):
        mcp_server.analyze_cbom(cbom_json, profile="unknown_profile")

    with pytest.raises(ValueError, match="JSON object"):
        mcp_server.analyze_cbom("[]", profile="nist_ir_8547")


def test_verify_kb_integrity_mcp_tool(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    from pqc_kb.verify.manifest import write_kb_manifest

    (tmp_path / "kb" / "entries" / "standards").mkdir(parents=True)
    (tmp_path / "kb" / "entries" / "standards" / "fips.md").write_text("# FIPS\n", encoding="utf-8")
    monkeypatch.setenv("PQC_KB_ROOT", str(tmp_path))

    missing = mcp_server.verify_kb_integrity()
    assert missing["ok"] is False
    assert missing["missing_files"] == ["kb/manifest.json"]

    write_kb_manifest(tmp_path)
    verified = mcp_server.verify_kb_integrity()
    assert verified["ok"] is True
    assert verified["mismatched_files"] == []


def test_scan_repo_crypto_mcp_tool(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("PQC_KB_ROOT", str(REPO_ROOT))
    target_dir = tmp_path / "repo"
    target_dir.mkdir()
    (target_dir / "crypto.py").write_text("KEY_EXCHANGE = 'X25519MLKEM768'\n", encoding="utf-8")

    payload = mcp_server.scan_repo_crypto(str(target_dir), profile="nist_ir_8547")
    cbom = payload["cbom"]
    report = payload["report"]
    assert isinstance(cbom, dict)
    assert isinstance(report, dict)
    assert cbom["bomFormat"] == "CycloneDX"
    assert report["readiness_score"] == 100
    assert report["total_crypto_assets"] == 1

    with pytest.raises(ValueError, match="Invalid profile"):
        mcp_server.scan_repo_crypto(str(target_dir), profile="bad_profile")


def test_ask_pqc_kb_mcp_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    from typing import cast

    monkeypatch.setenv("PQC_KB_ROOT", str(REPO_ROOT))
    answered = mcp_server.ask_pqc_kb("What does FIPS 203 standardize?", domain="standards")
    assert answered["abstain"] is False
    assert answered["mode"] == "extractive"
    citations = answered["citations"]
    assert isinstance(citations, list) and len(cast(list[object], citations)) >= 1

    abstained = mcp_server.ask_pqc_kb("xylophone banana unicorns")
    assert abstained["abstain"] is True
    assert abstained["mode"] == "abstained"

    with pytest.raises(ValueError, match="Invalid domain"):
        mcp_server.ask_pqc_kb("ML-KEM", domain="invalid-domain")


def test_generate_migration_roadmap_mcp_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    from typing import cast

    monkeypatch.setenv("PQC_KB_ROOT", str(REPO_ROOT))
    cbom_json = json.dumps(
        {
            "bomFormat": "CycloneDX",
            "specVersion": "1.6",
            "components": [
                {
                    "type": "cryptographic-asset",
                    "name": "RSA-2048",
                    "cryptoProperties": {"assetType": "algorithm"},
                },
                {
                    "type": "cryptographic-asset",
                    "name": "X25519MLKEM768",
                    "cryptoProperties": {"assetType": "algorithm"},
                },
            ],
        }
    )
    roadmap = mcp_server.generate_migration_roadmap_tool(cbom_json, profile="nist_ir_8547")
    assert roadmap["profile"] == "nist_ir_8547"
    assert roadmap["total_assets"] == 2
    assert roadmap["readiness_score"] == 50
    phases = roadmap["phases"]
    assert isinstance(phases, list) and len(cast(list[object], phases)) >= 1
    assert isinstance(roadmap["markdown"], str) and "RSA-2048" in roadmap["markdown"]

    with pytest.raises(ValueError, match="Invalid profile"):
        mcp_server.generate_migration_roadmap_tool(cbom_json, profile="bad_profile")

    with pytest.raises(ValueError, match="JSON object"):
        mcp_server.generate_migration_roadmap_tool("[]", profile="nist_ir_8547")
