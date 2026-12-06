"""Offline unit tests for document parsers."""

from __future__ import annotations

import json

from pqc_kb.parsers import (
    ParsedDocument,
    parse_html_bytes,
    parse_json_bytes,
    parse_pdf_bytes,
    parse_rfc_txt,
    parse_snapshot,
)


def _build_minimal_pdf(pages_text: list[str], *, title: str | None = None) -> bytes:
    """Construct a minimal valid multi-page PDF with extractable Helvetica text."""
    objects: list[bytes] = []
    # 1: Catalog, 2: Pages, 3: Font, then per-page (Page obj + Content stream)
    num_pages = len(pages_text)
    page_obj_ids = [4 + 2 * i for i in range(num_pages)]
    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)

    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids_str}] /Count {num_pages} >>".encode("ascii"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    for idx, text in enumerate(pages_text):
        page_id = 4 + 2 * idx
        content_id = page_id + 1
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream_data = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
        page_dict = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("ascii")
        content_dict = (
            f"<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
            + stream_data
            + b"\nendstream"
        )
        objects.append(page_dict)
        objects.append(content_dict)

    info_id: int | None = None
    if title is not None:
        info_id = len(objects) + 1
        escaped_title = title.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        objects.append(f"<< /Title ({escaped_title}) >>".encode("latin-1"))

    buf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for obj_id, body in enumerate(objects, start=1):
        offsets.append(len(buf))
        buf.extend(f"{obj_id} 0 obj\n".encode("ascii"))
        buf.extend(body)
        buf.extend(b"\nendobj\n")

    xref_offset = len(buf)
    total_objs = len(objects) + 1
    buf.extend(f"xref\n0 {total_objs}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    info_ref = f" /Info {info_id} 0 R" if info_id is not None else ""
    buf.extend(
        f"trailer\n<< /Size {total_objs} /Root 1 0 R{info_ref} >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    return bytes(buf)


def test_parse_pdf_bytes_preserves_page_anchors() -> None:
    pdf_bytes = _build_minimal_pdf(
        ["FIPS 203 ML-KEM Overview", "Parameter sets ML-KEM-768"],
        title="NIST FIPS 203",
    )
    doc = parse_pdf_bytes(pdf_bytes)

    assert isinstance(doc, ParsedDocument)
    assert doc.doc_type == "pdf"
    assert doc.title == "NIST FIPS 203"
    assert len(doc.sections) == 2
    assert doc.sections[0].anchor == "page-1"
    assert doc.sections[0].page == 1
    assert "ML-KEM Overview" in doc.sections[0].text
    assert doc.sections[1].anchor == "page-2"
    assert doc.sections[1].page == 2
    assert "ML-KEM-768" in doc.sections[1].text
    assert "ML-KEM-768" in doc.full_text


def test_parse_html_bytes_strips_noise_and_keeps_section_anchors() -> None:
    html = b"""
    <html>
      <head>
        <title>PQC Migration Guide</title>
        <style>.hidden { display: none; }</style>
        <script>console.log("ignore me");</script>
      </head>
      <body>
        <section id="intro">
          <h1>Introduction</h1>
          <p>Post-quantum cryptography protects against CRQC.</p>
        </section>
        <div id="section-2">
          <h2>Hybrid Key Exchange</h2>
          <p>Use X25519MLKEM768 in TLS 1.3.</p>
        </div>
      </body>
    </html>
    """
    doc = parse_html_bytes(html)

    assert doc.doc_type == "html"
    assert doc.title == "PQC Migration Guide"
    assert "ignore me" not in doc.full_text
    assert "display: none" not in doc.full_text
    assert [sec.anchor for sec in doc.sections] == ["intro", "section-2"]
    assert doc.sections[0].heading == "Introduction"
    assert "CRQC" in doc.sections[0].text
    assert doc.sections[1].heading == "Hybrid Key Exchange"
    assert "X25519MLKEM768" in doc.sections[1].text


def test_parse_html_bytes_fallback_document_section() -> None:
    html = b"<html><body><h1>Standalone Note</h1><p>Single paragraph.</p></body></html>"
    doc = parse_html_bytes(html)
    assert doc.title == "Standalone Note"
    assert len(doc.sections) == 1
    assert doc.sections[0].anchor == "document"
    assert "Single paragraph." in doc.sections[0].text


def test_parse_rfc_txt_splits_numbered_sections() -> None:
    rfc = (
        b"RFC 9180: Hybrid Public Key Encryption\n\n"
        b"1. Introduction\n"
        b"HPKE provides public key encryption of arbitrary-sized plaintexts.\n\n"
        b"2.1. Key Encapsulation\n"
        b"KEMs produce a shared secret and encapsulated key.\n\n"
        b"2.2. Key Derivation\n"
        b"KDFs expand the shared secret.\n"
    )

    doc = parse_rfc_txt(rfc)
    assert doc.doc_type == "rfc_txt"
    assert doc.title == "RFC 9180: Hybrid Public Key Encryption"
    assert [sec.anchor for sec in doc.sections] == ["section-1", "section-2.1", "section-2.2"]
    assert doc.sections[0].heading == "1. Introduction"
    assert "arbitrary-sized plaintexts" in doc.sections[0].text
    assert doc.sections[1].heading == "2.1. Key Encapsulation"
    assert "encapsulated key" in doc.sections[1].text


def test_parse_json_bytes_and_snapshot_dispatch() -> None:
    payload = json.dumps({"title": "CVE-2025-0001", "severity": "HIGH", "details": {"cvss": 8.1}})
    doc = parse_json_bytes(payload.encode("utf-8"))
    assert doc.doc_type == "json"
    assert doc.title == "CVE-2025-0001"
    assert [sec.anchor for sec in doc.sections] == ["title", "severity", "details"]

    md_doc = parse_snapshot(b"# Release v1.0\nAdded ML-DSA support.\n", "markdown")
    assert md_doc.doc_type == "markdown"
    assert md_doc.sections[0].anchor == "release-v1-0"

    gh_doc = parse_snapshot(b'{"tag_name": "v0.12.0", "body": "liboqs release"}', "github_release")
    assert gh_doc.doc_type == "github_release"
    assert gh_doc.title == "v0.12.0"
