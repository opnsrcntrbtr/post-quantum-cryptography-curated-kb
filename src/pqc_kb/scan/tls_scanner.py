"""TLS endpoint scanner emitting CycloneDX 1.6 CBOM JSON."""

from __future__ import annotations

import re
import socket
import ssl

from pqc_kb.scan.repo_scanner import (
    CBOMAlgorithmProperties,
    CBOMComponent,
    CBOMCryptoProperties,
    CBOMDocument,
    CBOMEvidence,
    CBOMOccurrence,
)

# DER-encoded SubjectPublicKeyInfo OID byte sequences for stdlib-only cert inspection.
_OID_RSA = b"\x2a\x86\x48\x86\xf7\x0d\x01\x01\x01"
_OID_P256 = b"\x2a\x86\x48\xce\x3d\x03\x01\x07"
_OID_P384 = b"\x2b\x81\x04\x00\x22"
_OID_ED25519 = b"\x2b\x65\x70"


def _infer_cert_primitive(cert_algo: str) -> str:
    upper = cert_algo.upper()
    if "RSA" in upper:
        return "pke"
    return "signature"


def _extract_cipher_algorithms(cipher_name: str) -> list[tuple[str, str]]:
    """Extract canonical algorithm names and primitives from a TLS cipher suite string."""
    upper = cipher_name.upper()
    found: list[tuple[str, str]] = []

    if "X25519MLKEM768" in re.sub(r"[-_]", "", upper):
        found.append(("X25519MLKEM768", "kem"))
    elif "MLKEM1024" in re.sub(r"[-_]", "", upper):
        found.append(("ML-KEM-1024", "kem"))
    elif "MLKEM768" in re.sub(r"[-_]", "", upper):
        found.append(("ML-KEM-768", "kem"))
    elif re.search(r"(?<![A-Z0-9])ECDHE?(?![A-Z0-9])", upper):
        found.append(("ECDH", "key-agree"))
    elif re.search(r"(?<![A-Z0-9])DHE?(?![A-Z0-9])", upper):
        found.append(("DH", "key-agree"))
    elif "X25519" in upper:
        found.append(("X25519", "key-agree"))

    if re.search(r"AES[-_]?256", upper):
        found.append(("AES-256", "block-cipher"))
    elif re.search(r"AES[-_]?128", upper):
        found.append(("AES-128", "block-cipher"))

    if re.search(r"SHA[-_]?384", upper):
        found.append(("SHA-384", "hash"))
    elif re.search(r"SHA[-_]?256", upper):
        found.append(("SHA-256", "hash"))
    elif re.search(r"SHA[-_]?1(?![0-9])|[-_]SHA$", upper):
        found.append(("SHA-1", "hash"))

    return found


def _detect_cert_algo_from_der(der_cert: bytes | None, cipher_name: str) -> str:
    """Infer certificate public-key algorithm from DER bytes or cipher suite."""
    if der_cert:
        if _OID_P256 in der_cert:
            return "ECDSA-P256"
        if _OID_P384 in der_cert:
            return "ECDSA-P384"
        if _OID_ED25519 in der_cert:
            return "Ed25519"
        if _OID_RSA in der_cert:
            return "RSA-2048"
    upper = cipher_name.upper()
    if "ECDSA" in upper:
        return "ECDSA-P256"
    if "RSA" in upper:
        return "RSA-2048"
    return "unknown"


def tls_info_to_cbom(
    host: str,
    port: int,
    tls_version: str,
    cipher_name: str,
    cert_algo: str,
) -> dict[str, object]:
    """Convert observed TLS handshake metadata into a CycloneDX 1.6 CBOM dictionary."""
    location = f"{host}:{port}"
    algorithms: list[tuple[str, str]] = _extract_cipher_algorithms(cipher_name)

    cleaned_cert = cert_algo.strip()
    if cleaned_cert and cleaned_cert.lower() != "unknown":
        algorithms.append((cleaned_cert, _infer_cert_primitive(cleaned_cert)))

    seen: set[str] = set()
    components: list[CBOMComponent] = []
    for alg_name, primitive in algorithms:
        key = alg_name.upper()
        if key in seen:
            continue
        seen.add(key)
        slug = re.sub(r"[^a-z0-9]+", "-", alg_name.lower()).strip("-")
        components.append(
            CBOMComponent(
                bom_ref=f"tls-{slug}",
                name=alg_name,
                cryptoProperties=CBOMCryptoProperties(
                    algorithmProperties=CBOMAlgorithmProperties(primitive=primitive)
                ),
                evidence=CBOMEvidence(occurrences=[CBOMOccurrence(location=location)]),
            )
        )

    doc = CBOMDocument(components=components)
    payload = doc.model_dump(by_alias=True, exclude_none=True)
    payload["metadata"] = {
        "component": {"type": "application", "name": location},
        "properties": [
            {"name": "tls:version", "value": tls_version},
            {"name": "tls:cipher", "value": cipher_name},
            {"name": "tls:cert_algo", "value": cert_algo},
        ],
    }
    return payload


def scan_tls_to_cbom(
    host: str,
    port: int = 443,
    *,
    timeout: float = 5.0,
) -> dict[str, object]:
    """Probe a live TLS endpoint using stdlib `ssl` + `socket` and emit a CycloneDX 1.6 CBOM."""
    ctx = ssl.create_default_context()
    with (
        socket.create_connection((host, port), timeout=timeout) as raw_sock,
        ctx.wrap_socket(raw_sock, server_hostname=host) as tls_sock,
    ):
        tls_version = tls_sock.version() or "unknown"
        cipher_info = tls_sock.cipher()
        cipher_name = cipher_info[0] if cipher_info else "unknown"
        der_cert = tls_sock.getpeercert(binary_form=True)

    cert_algo = _detect_cert_algo_from_der(der_cert, cipher_name)
    return tls_info_to_cbom(host, port, tls_version, cipher_name, cert_algo)
