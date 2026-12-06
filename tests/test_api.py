from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import cast

import httpx
import pytest
from fastapi.testclient import TestClient

from pqc_kb.api import app

client: httpx.Client = cast(httpx.Client, TestClient(app))


def test_explorer_home_renders_html() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    body = response.text
    assert "PQC Curated Knowledge Base Explorer" in body
    assert "Grounded Search" in body
    assert "Claim Verifier" in body
    assert "Entries &amp; Citations" in body
    assert "Lineage Graph" in body
    assert "CBOM Readiness" in body
    assert "Grounded Q&amp;A" in body
    assert "/api/health" in body
    assert "/api/entries" in body
    assert "/api/search" in body
    assert "/api/verify" in body
    assert "/api/lineage" in body
    assert "/api/graph" in body
    assert "/api/cbom/analyze" in body
    assert "/api/ask" in body


def test_health_endpoint() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    data = cast(dict[str, object], response.json())
    assert data["status"] == "ok"
    assert data["valid"] is True
    assert isinstance(data["entries"], int) and data["entries"] >= 5
    assert isinstance(data["claims"], int) and data["claims"] >= 10
    assert isinstance(data["edges"], int) and data["edges"] >= 1
    assert isinstance(data["sources"], int) and data["sources"] >= 15


def test_list_entries_and_filters() -> None:
    response = client.get("/api/entries")
    assert response.status_code == 200
    entries = cast(list[dict[str, object]], response.json())
    assert len(entries) >= 5
    first = entries[0]
    assert "frontmatter" in first
    assert "body_excerpt" in first

    filtered = client.get("/api/entries", params={"domain": "standards", "tier": "T1"})
    assert filtered.status_code == 200
    std_entries = cast(list[dict[str, object]], filtered.json())
    assert len(std_entries) >= 1
    for item in std_entries:
        fm = cast(dict[str, object], item["frontmatter"])
        assert fm["domain"] == "standards"
        assert fm["credibility_tier"] == "T1"

    empty_status = client.get("/api/entries", params={"status": "retracted"})
    assert empty_status.status_code == 200
    assert empty_status.json() == []


def test_get_entry_detail_and_404() -> None:
    response = client.get("/api/entries/nist-fips-203-ml-kem")
    assert response.status_code == 200
    data = cast(dict[str, object], response.json())
    fm = cast(dict[str, object], data["frontmatter"])
    assert fm["id"] == "nist-fips-203-ml-kem"
    assert isinstance(data["body"], str) and "ML-KEM-768" in data["body"]
    claims = cast(list[dict[str, object]], data["claims"])
    assert len(claims) >= 1
    assert all(c["entry_id"] == "nist-fips-203-ml-kem" for c in claims)
    edges = cast(list[dict[str, object]], data["edges"])
    assert len(edges) >= 1

    not_found = client.get("/api/entries/does-not-exist-entry")
    assert not_found.status_code == 404


def test_list_claims_filters() -> None:
    all_res = client.get("/api/claims")
    assert all_res.status_code == 200
    all_claims = cast(list[dict[str, object]], all_res.json())
    assert len(all_claims) >= 10

    by_entry = client.get("/api/claims", params={"entry_id": "nist-fips-203-ml-kem", "tier": "T1"})
    assert by_entry.status_code == 200
    entry_claims = cast(list[dict[str, object]], by_entry.json())
    assert len(entry_claims) >= 1
    assert all(
        c["entry_id"] == "nist-fips-203-ml-kem" and c["credibility_tier"] == "T1"
        for c in entry_claims
    )

    verified = client.get("/api/claims", params={"verified_only": True})
    assert verified.status_code == 200
    verified_claims = cast(list[dict[str, object]], verified.json())
    assert all(c["quote_verified"] is True for c in verified_claims)


def test_graph_endpoint_and_entity_filter() -> None:
    res = client.get("/api/graph")
    assert res.status_code == 200
    data = cast(dict[str, object], res.json())
    assert "as_of" in data
    edges = cast(list[dict[str, object]], data["edges"])
    assert len(edges) >= 1

    filtered = client.get("/api/graph", params={"entity": "nist-fips-203-ml-kem"})
    assert filtered.status_code == 200
    f_data = cast(dict[str, object], filtered.json())
    f_edges = cast(list[dict[str, object]], f_data["edges"])
    assert len(f_edges) >= 1
    for edge in f_edges:
        src = str(edge["source"]).lower()
        tgt = str(edge["target"]).lower()
        assert "nist-fips-203-ml-kem" in src or "nist-fips-203-ml-kem" in tgt


def test_search_hit_and_abstain() -> None:
    hit = client.get("/api/search", params={"q": "ML-KEM-768", "limit": 5})
    assert hit.status_code == 200
    data = cast(dict[str, object], hit.json())
    assert data["abstain"] is False
    results = cast(list[dict[str, object]], data["results"])
    assert 1 <= len(results) <= 5
    top = results[0]
    assert top["credibility_tier"] in ("T1", "T2", "T3", "T4")
    assert isinstance(top["source_url"], str) and top["source_url"].startswith("https://")
    assert isinstance(top["as_of"], str) and len(top["as_of"]) > 0
    assert top["quote_span"] is not None

    abstain_res = client.get("/api/search", params={"q": "xyzzy-nonexistent-gibberish-term"})
    assert abstain_res.status_code == 200
    abstain_data = cast(dict[str, object], abstain_res.json())
    assert abstain_data["abstain"] is True
    assert abstain_data["results"] == []


def test_search_respects_superseded_and_root_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entries_dir = tmp_path / "kb" / "entries" / "standards"
    entries_dir.mkdir(parents=True)
    (entries_dir / "old-draft.md").write_text(
        """---
id: old-draft
title: "Old PQC Draft"
domain: standards
status: superseded
credibility_tier: T2
credibility_score: 60
as_of: "2026-01-01"
published_at: "2025-01-01"
last_verified_at: "2026-01-01"
supersedes: []
superseded_by: "new-std"
tags:
  - kyber
sources:
  - url: "https://example.org/old"
    sha256: null
    snapshot_status: "pending"
    r2_key: null
    fetched_at: null
    doc_type: "html"
---

Old PQC Draft body mentioning Kyber.
""",
        encoding="utf-8",
    )
    (tmp_path / "kb" / "claims.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "kb" / "graph.json").write_text(
        json.dumps({"as_of": "2026-01-01", "edges": []}), encoding="utf-8"
    )
    monkeypatch.setenv("PQC_KB_ROOT", str(tmp_path))

    excluded = client.get("/api/search", params={"q": "Kyber"})
    assert excluded.status_code == 200
    assert cast(dict[str, object], excluded.json())["abstain"] is True

    included = client.get("/api/search", params={"q": "Kyber", "include_superseded": True})
    assert included.status_code == 200
    inc_data = cast(dict[str, object], included.json())
    assert inc_data["abstain"] is False
    assert len(cast(list[object], inc_data["results"])) == 1


def test_verify_claim_endpoint() -> None:
    supported = client.get("/api/verify", params={"claim": "FIPS 203 standardizes ML-KEM-768"})
    assert supported.status_code == 200
    sup_data = cast(dict[str, object], supported.json())
    assert sup_data["verdict"] == "supported"
    assert len(cast(list[object], sup_data["supporting_claims"])) >= 1

    insufficient = client.get("/api/verify", params={"claim": "xyzzy-nonexistent-pqc-claim"})
    assert insufficient.status_code == 200
    ins_data = cast(dict[str, object], insufficient.json())
    assert ins_data["verdict"] == "insufficient_evidence"
    assert ins_data["supporting_claims"] == []


def test_lineage_endpoint() -> None:
    res = client.get("/api/lineage/nist-fips-203-ml-kem", params={"depth": 2})
    assert res.status_code == 200
    data = cast(dict[str, object], res.json())
    assert data["entity"] == "nist-fips-203-ml-kem"
    assert data["depth"] == 2
    nodes = cast(list[str], data["nodes"])
    assert "nist-fips-203-ml-kem" in nodes
    edges = cast(list[dict[str, object]], data["edges"])
    assert len(edges) >= 1


def test_api_imports_without_optional_extras() -> None:
    """Verify `pqc_kb.api` and `/api/health` work when optional extras are absent (Vercel)."""
    script = """
import sys

BLOCKED = {
    "rapidfuzz",
    "pypdf",
    "bs4",
    "tenacity",
    "fastembed",
    "pyarrow",
    "sqlite_vec",
    "huggingface_hub",
    "mcp",
}

class BlockExtrasFinder:
    def find_spec(self, fullname, path=None, target=None):
        top = fullname.split(".")[0]
        if top in BLOCKED:
            raise ModuleNotFoundError(f"No module named {top!r}", name=top)
        return None

sys.meta_path.insert(0, BlockExtrasFinder())

from fastapi.testclient import TestClient
from pqc_kb.api import app

resp = TestClient(app).get("/api/health")
assert resp.status_code == 200, resp.text
assert resp.json()["status"] == "ok"
"""
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_cbom_analyze_endpoint() -> None:
    payload = {
        "profile": "eu_bsi_hybrid",
        "cbom": {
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
                {
                    "type": "cryptographic-asset",
                    "name": "AES-256-GCM",
                    "cryptoProperties": {"assetType": "algorithm"},
                },
            ],
        },
    }
    res = client.post("/api/cbom/analyze", json=payload)
    assert res.status_code == 200
    data = cast(dict[str, object], res.json())
    assert data["profile"] == "eu_bsi_hybrid"
    assert data["total_crypto_assets"] == 3
    assert data["readiness_score"] == 67

    invalid = client.post(
        "/api/cbom/analyze",
        json={"profile": "invalid_profile", "cbom": {"components": []}},
    )
    assert invalid.status_code == 422


def test_manifest_endpoint_missing_and_present(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from pqc_kb.verify.manifest import write_kb_manifest

    (tmp_path / "kb" / "entries" / "standards").mkdir(parents=True)
    (tmp_path / "kb" / "entries" / "standards" / "fips.md").write_text("# FIPS\n", encoding="utf-8")
    monkeypatch.setenv("PQC_KB_ROOT", str(tmp_path))

    absent_res = client.get("/api/manifest")
    assert absent_res.status_code == 200
    absent_data = cast(dict[str, object], absent_res.json())
    absent_manifest = cast(dict[str, object], absent_data["manifest"])
    absent_verif = cast(dict[str, object], absent_data["verification"])
    assert absent_manifest["file_count"] == 1
    assert absent_verif["ok"] is False
    assert absent_verif["missing_files"] == ["kb/manifest.json"]

    written = write_kb_manifest(tmp_path)
    present_res = client.get("/api/manifest")
    assert present_res.status_code == 200
    present_data = cast(dict[str, object], present_res.json())
    present_manifest = cast(dict[str, object], present_data["manifest"])
    present_verif = cast(dict[str, object], present_data["verification"])
    assert present_manifest["root_sha256"] == written.root_sha256
    assert present_verif["ok"] is True
    assert present_verif["expected_root_sha256"] == written.root_sha256


def test_ask_endpoint_grounded_and_abstention() -> None:
    hit_res = client.post(
        "/api/ask",
        json={"question": "What does FIPS 203 standardize?", "domain": "standards"},
    )
    assert hit_res.status_code == 200
    hit_data = cast(dict[str, object], hit_res.json())
    assert hit_data["abstain"] is False
    assert hit_data["mode"] == "extractive"
    citations = cast(list[dict[str, object]], hit_data["citations"])
    assert len(citations) >= 1
    assert "ML-KEM" in cast(str, hit_data["answer"])

    abstain_res = client.post(
        "/api/ask",
        json={"question": "xylophone banana unicorns"},
    )
    assert abstain_res.status_code == 200
    abstain_data = cast(dict[str, object], abstain_res.json())
    assert abstain_data["abstain"] is True
    assert abstain_data["mode"] == "abstained"

    empty_res = client.post("/api/ask", json={"question": "   "})
    assert empty_res.status_code == 422


def test_roadmap_endpoint_and_explorer_ui() -> None:
    payload = {
        "profile": "nist_ir_8547",
        "cbom": {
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
        },
    }
    res = client.post("/api/roadmap", json=payload)
    assert res.status_code == 200
    data = cast(dict[str, object], res.json())
    assert data["profile"] == "nist_ir_8547"
    assert data["total_assets"] == 2
    assert data["readiness_score"] == 50
    phases = cast(list[dict[str, object]], data["phases"])
    assert len(phases) >= 1
    assert "RSA-2048" in cast(str, data["markdown"])

    invalid = client.post(
        "/api/roadmap",
        json={"profile": "invalid_profile", "cbom": {"components": []}},
    )
    assert invalid.status_code == 422

    home_res = client.get("/")
    assert home_res.status_code == 200
    assert "Generate 2026-2035 Roadmap" in home_res.text
    assert "/api/roadmap" in home_res.text


def test_explorer_qubit_mascot_tour_dock_theme_and_shortcuts() -> None:
    response = client.get("/")
    assert response.status_code == 200
    body = response.text

    # Qubit the Lattice Owl mascot SVG + 4 expressive moods
    assert 'data-mascot="qubit"' in body
    assert "setQubitMood" in body
    for mood in ("curious", "verified", "alert", "celebrating"):
        assert mood in body

    # First-visit interactive Spotlight Tour + /api/manifest badge
    assert "pqc_kb_tour_seen_v1" in body
    assert "/api/manifest" in body
    assert "Replay Tour" in body
    assert "Skip Tour" in body
    assert "1 / 7" in body

    # Collapsible Floating Mascot Guide Dock + Try Example payloads
    assert 'id="qubit-dock"' in body
    assert "Try Example" in body
    assert "What are the NIST IR 8547 transition deadlines?" in body
    assert "PQC Key Establishment hybrid policy" in body
    assert "nist-fips-203-ml-kem" in body

    # Theme toggle, keyboard shortcuts, and copy-to-clipboard
    assert 'data-theme="dark"' in body
    assert "pqc_kb_theme_v1" in body
    assert "toggleTheme" in body
    assert "focusActiveInput" in body
    assert '"Escape"' in body
    assert "Copied!" in body


