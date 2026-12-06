"""Offline tests for static repository and TLS CBOM scanners."""

from __future__ import annotations

import ssl
from pathlib import Path
from typing import cast

import pytest

from pqc_kb.cbom import analyze_cbom_dict
from pqc_kb.scan import scan_repo_to_cbom, scan_tls_to_cbom, tls_info_to_cbom

ROOT = Path(__file__).resolve().parent.parent


def test_scan_repo_to_cbom_all_primitives_and_analyzer(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text(
        "\n".join(
            [
                "KEY_TYPE = 'RSA-2048'",
                "BACKUP_KEY = 'RSA-4096'",
                "SIG = 'ECDSA-P256'",
                "KEX = 'ECDH'",
                "CURVE = 'X25519'",
                "SIGNER = 'Ed25519'",
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / "crypto.ts").write_text(
        "\n".join(
            [
                "export const cipher = 'AES-128-CBC';",
                "export const strongCipher = 'AES-256-GCM';",
                "export const legacyHash = 'SHA-1';",
                "export const hashAlg = 'SHA-256';",
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / "pqc.go").write_text(
        "\n".join(
            [
                'const kem = "ML-KEM-768"',
                'const kemHigh = "ML-KEM-1024"',
                'const dsa = "ML-DSA-65"',
                'const slh = "SLH-DSA-SHA2-128s"',
                'const tlsHybrid = "X25519MLKEM768"',
                'const sshHybrid = "mlkem768x25519-sha256"',
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / "Dockerfile").write_text("ENV TLS_CIPHER=AES-256-GCM\n", encoding="utf-8")

    # Ignored directories must never be scanned.
    for ignored in (".git", ".venv", "node_modules", "target", "dist", ".cache"):
        ignored_dir = tmp_path / ignored
        ignored_dir.mkdir()
        (ignored_dir / "leak.py").write_text("ALGO = 'RSA-1024'\n", encoding="utf-8")

    cbom = scan_repo_to_cbom(tmp_path)
    assert cbom["bomFormat"] == "CycloneDX"
    assert cbom["specVersion"] == "1.6"

    components = cast("list[dict[str, object]]", cbom["components"])
    names = {cast("str", c["name"]) for c in components}
    expected = {
        "RSA-2048",
        "RSA-4096",
        "ECDSA-P256",
        "ECDH",
        "X25519",
        "Ed25519",
        "AES-128",
        "AES-256",
        "SHA-1",
        "SHA-256",
        "ML-KEM-768",
        "ML-KEM-1024",
        "ML-DSA-65",
        "SLH-DSA",
        "X25519MLKEM768",
        "mlkem768x25519-sha256",
    }
    assert names == expected

    for comp in components:
        assert comp["type"] == "cryptographic-asset"
        assert isinstance(comp["bom-ref"], str)
        crypto_props = cast("dict[str, object]", comp["cryptoProperties"])
        alg_props = cast("dict[str, object]", crypto_props["algorithmProperties"])
        assert isinstance(alg_props["primitive"], str)
        evidence = cast("dict[str, object]", comp["evidence"])
        occurrences = cast("list[dict[str, object]]", evidence["occurrences"])
        assert len(occurrences) >= 1

    report = analyze_cbom_dict(cbom, root=ROOT, profile="nist_ir_8547")
    assert report.total_crypto_assets == 16
    assert all(f.quantum_risk != "unknown" for f in report.findings)
    assert report.quantum_safe_count == 8
    assert report.vulnerable_count == 8


def test_scan_repo_respects_max_files_and_missing_dir(tmp_path: Path) -> None:
    for idx in range(5):
        (tmp_path / f"f{idx}.py").write_text("ALG = 'RSA-2048'\n", encoding="utf-8")

    cbom = scan_repo_to_cbom(tmp_path, max_files=2)
    components = cast("list[dict[str, object]]", cbom["components"])
    assert len(components) == 1
    evidence = cast("dict[str, object]", components[0]["evidence"])
    occurrences = cast("list[dict[str, object]]", evidence["occurrences"])
    assert len(occurrences) == 2

    with pytest.raises(FileNotFoundError):
        scan_repo_to_cbom(tmp_path / "does-not-exist")


def test_tls_info_to_cbom_classical_and_pqc_profiles() -> None:
    classical_cbom = tls_info_to_cbom(
        "legacy.example.com",
        443,
        "TLSv1.2",
        "ECDHE-RSA-AES128-GCM-SHA1",
        "RSA-2048",
    )
    assert classical_cbom["bomFormat"] == "CycloneDX"
    assert classical_cbom["specVersion"] == "1.6"

    classical_report = analyze_cbom_dict(classical_cbom, root=ROOT, profile="nist_ir_8547")
    algs = {f.algorithm for f in classical_report.findings}
    assert {"ECDH", "AES-128", "SHA-1", "RSA-2048"} <= algs
    assert classical_report.vulnerable_count >= 3
    assert classical_report.readiness_score < 100

    pqc_cbom = tls_info_to_cbom(
        "pq.example.com",
        443,
        "TLSv1.3",
        "TLS_AES_256_GCM_SHA384-X25519MLKEM768",
        "ML-DSA-65",
    )
    pqc_report = analyze_cbom_dict(pqc_cbom, root=ROOT, profile="nist_ir_8547")
    assert pqc_report.total_crypto_assets == 4
    assert pqc_report.quantum_safe_count == 4
    assert pqc_report.vulnerable_count == 0
    assert pqc_report.readiness_score == 100


def test_scan_tls_to_cbom_offline_mock(monkeypatch: pytest.MonkeyPatch) -> None:
    class _FakeTLSSocket:
        def __enter__(self) -> _FakeTLSSocket:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def version(self) -> str:
            return "TLSv1.3"

        def cipher(self) -> tuple[str, str, int]:
            return ("TLS_AES_256_GCM_SHA384", "TLSv1.3", 256)

        def getpeercert(self, binary_form: bool = False) -> bytes:
            assert binary_form is True
            # Contains P-256 OID bytes
            return b"\x30\x10\x2a\x86\x48\xce\x3d\x03\x01\x07\x00"

    class _FakeRawSocket:
        def __enter__(self) -> _FakeRawSocket:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    class _FakeSSLContext:
        def wrap_socket(self, sock: object, server_hostname: str) -> _FakeTLSSocket:
            assert server_hostname == "mock.example.com"
            return _FakeTLSSocket()

    def _fake_create_connection(
        address: tuple[str, int], timeout: float = 5.0
    ) -> _FakeRawSocket:
        assert address == ("mock.example.com", 8443)
        assert timeout == 2.5
        return _FakeRawSocket()

    monkeypatch.setattr(ssl, "create_default_context", lambda: _FakeSSLContext())
    monkeypatch.setattr("pqc_kb.scan.tls_scanner.socket.create_connection", _fake_create_connection)

    cbom = scan_tls_to_cbom("mock.example.com", 8443, timeout=2.5)
    report = analyze_cbom_dict(cbom, root=ROOT, profile="nist_ir_8547")
    algs = {f.algorithm for f in report.findings}
    assert algs == {"AES-256", "SHA-384", "ECDSA-P256"}
    assert report.quantum_safe_count == 2
    assert report.vulnerable_count == 1
