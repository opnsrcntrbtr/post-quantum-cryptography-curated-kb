"""Static repository scanner emitting CycloneDX 1.6 CBOM JSON."""

from __future__ import annotations

import os
import re
from pathlib import Path

from pydantic import BaseModel, Field

SCAN_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".py",
        ".ts",
        ".js",
        ".go",
        ".rs",
        ".java",
        ".toml",
        ".json",
        ".yaml",
        ".conf",
    }
)
SCAN_FILENAMES: frozenset[str] = frozenset({"Dockerfile"})
SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".venv",
        "node_modules",
        "target",
        "dist",
        ".cache",
    }
)


class CBOMOccurrence(BaseModel):
    """Single source occurrence for a cryptographic asset."""

    location: str
    line: int | None = None


class CBOMEvidence(BaseModel):
    """Evidence block containing source occurrences."""

    occurrences: list[CBOMOccurrence] = Field(default_factory=list)


class CBOMAlgorithmProperties(BaseModel):
    """CycloneDX algorithmProperties block."""

    primitive: str


class CBOMCryptoProperties(BaseModel):
    """CycloneDX cryptoProperties block."""

    assetType: str = "algorithm"
    algorithmProperties: CBOMAlgorithmProperties


class CBOMComponent(BaseModel):
    """CycloneDX 1.6 cryptographic-asset component."""

    type: str = "cryptographic-asset"
    bom_ref: str = Field(serialization_alias="bom-ref")
    name: str
    cryptoProperties: CBOMCryptoProperties
    evidence: CBOMEvidence


class CBOMDocument(BaseModel):
    """CycloneDX 1.6 CBOM document."""

    bomFormat: str = "CycloneDX"
    specVersion: str = "1.6"
    version: int = 1
    components: list[CBOMComponent] = Field(default_factory=list)


# Order matters: more specific / hybrid patterns appear before component substrings.
_PRIMITIVE_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "X25519MLKEM768",
        "kem",
        re.compile(r"(?<![A-Za-z0-9])X25519[-_]?ML[-_]?KEM[-_]?768(?![A-Za-z0-9])", re.I),
    ),
    (
        "mlkem768x25519-sha256",
        "kem",
        re.compile(r"(?<![A-Za-z0-9])mlkem768x25519[-_]sha256(?![A-Za-z0-9])", re.I),
    ),
    (
        "ML-KEM-1024",
        "kem",
        re.compile(r"(?<![A-Za-z0-9])ML[-_\s]?KEM[-_\s]?1024(?![A-Za-z0-9])", re.I),
    ),
    (
        "ML-KEM-768",
        "kem",
        re.compile(r"(?<![A-Za-z0-9])ML[-_\s]?KEM[-_\s]?768(?![A-Za-z0-9])", re.I),
    ),
    (
        "ML-DSA-65",
        "signature",
        re.compile(r"(?<![A-Za-z0-9])ML[-_\s]?DSA[-_\s]?65(?![A-Za-z0-9])", re.I),
    ),
    (
        "SLH-DSA",
        "signature",
        re.compile(
            r"(?<![A-Za-z0-9])SLH[-_\s]?DSA(?:[-_\s]?(?:SHA2|SHAKE)[-_]?\d+[sf])?(?![A-Za-z0-9])",
            re.I,
        ),
    ),
    (
        "RSA-2048",
        "pke",
        re.compile(
            r"(?<![A-Za-z0-9])RSA[-_\s]?2048(?![A-Za-z0-9])"
            r"|rsa\.generate_private_key\([^)]*key_size\s*=\s*2048\b",
            re.I,
        ),
    ),
    (
        "RSA-4096",
        "pke",
        re.compile(
            r"(?<![A-Za-z0-9])RSA[-_\s]?4096(?![A-Za-z0-9])"
            r"|rsa\.generate_private_key\([^)]*key_size\s*=\s*4096\b",
            re.I,
        ),
    ),
    (
        "ECDSA-P256",
        "signature",
        re.compile(
            r"(?<![A-Za-z0-9])(?:ECDSA[-_\s]?P[-_]?256|secp256r1|prime256v1)(?![A-Za-z0-9])",
            re.I,
        ),
    ),
    (
        "ECDH",
        "key-agree",
        re.compile(r"(?<![A-Za-z0-9])ECDHE?(?![A-Za-z0-9])", re.I),
    ),
    (
        "X25519",
        "key-agree",
        re.compile(r"(?<![A-Za-z0-9])X25519(?![A-Za-z0-9])", re.I),
    ),
    (
        "Ed25519",
        "signature",
        re.compile(r"(?<![A-Za-z0-9])Ed25519(?![A-Za-z0-9])", re.I),
    ),
    (
        "AES-128",
        "block-cipher",
        re.compile(
            r"(?<![A-Za-z0-9])AES[-_\s]?128(?:[-_\s]?(?:GCM|CBC|CTR|CCM|ECB|CFB|OFB))?(?![A-Za-z0-9])",
            re.I,
        ),
    ),
    (
        "AES-256",
        "block-cipher",
        re.compile(
            r"(?<![A-Za-z0-9])AES[-_\s]?256(?:[-_\s]?(?:GCM|CBC|CTR|CCM|ECB|CFB|OFB))?(?![A-Za-z0-9])",
            re.I,
        ),
    ),
    (
        "SHA-1",
        "hash",
        re.compile(r"(?<![A-Za-z0-9])SHA[-_]?1(?![A-Za-z0-9])", re.I),
    ),
    (
        "SHA-256",
        "hash",
        re.compile(r"(?<!mlkem768x25519-)(?<![A-Za-z0-9])SHA[-_]?256(?![A-Za-z0-9])", re.I),
    ),
)


def _is_scannable_file(path: Path) -> bool:
    return path.name in SCAN_FILENAMES or path.suffix.lower() in SCAN_EXTENSIONS


def _iter_repo_files(target_dir: Path, max_files: int) -> list[Path]:
    if max_files <= 0:
        return []
    collected: list[Path] = []
    for root_str, dirnames, filenames in os.walk(target_dir):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        root_path = Path(root_str)
        for fname in sorted(filenames):
            candidate = root_path / fname
            if _is_scannable_file(candidate):
                collected.append(candidate)
                if len(collected) >= max_files:
                    return collected
    return collected


def scan_repo_to_cbom(target_dir: Path, *, max_files: int = 500) -> dict[str, object]:
    """Statically scan a repository directory and emit a CycloneDX 1.6 CBOM dictionary."""
    resolved = target_dir.resolve()
    if not resolved.exists():
        msg = f"Target directory does not exist: {target_dir}"
        raise FileNotFoundError(msg)
    if not resolved.is_dir():
        msg = f"Target path is not a directory: {target_dir}"
        raise NotADirectoryError(msg)

    occurrences_by_alg: dict[str, list[CBOMOccurrence]] = {}
    primitive_by_alg: dict[str, str] = {}

    for file_path in _iter_repo_files(resolved, max_files):
        try:
            text = file_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        rel_path = file_path.relative_to(resolved).as_posix()
        for line_no, line in enumerate(text.splitlines(), start=1):
            for alg_name, primitive, pattern in _PRIMITIVE_RULES:
                if pattern.search(line):
                    primitive_by_alg[alg_name] = primitive
                    occurrences_by_alg.setdefault(alg_name, []).append(
                        CBOMOccurrence(location=rel_path, line=line_no)
                    )

    components: list[CBOMComponent] = []
    for alg_name, occurrences in occurrences_by_alg.items():
        slug = re.sub(r"[^a-z0-9]+", "-", alg_name.lower()).strip("-")
        components.append(
            CBOMComponent(
                bom_ref=f"crypto-{slug}",
                name=alg_name,
                cryptoProperties=CBOMCryptoProperties(
                    algorithmProperties=CBOMAlgorithmProperties(
                        primitive=primitive_by_alg[alg_name]
                    )
                ),
                evidence=CBOMEvidence(occurrences=occurrences),
            )
        )

    doc = CBOMDocument(components=components)
    return doc.model_dump(by_alias=True, exclude_none=True)
