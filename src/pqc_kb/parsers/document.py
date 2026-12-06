"""Parsers for converting raw source snapshots into structured sections."""

from __future__ import annotations

import io
import json
import re
from typing import cast

from bs4 import BeautifulSoup, Tag
from pydantic import BaseModel, Field
from pypdf import PdfReader

from pqc_kb.schemas import DocType

_RFC_HEADER_RE = re.compile(r"^(\d+(?:\.\d+)*\.)\s+(.+?)\s*$")
_MD_HEADER_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_WHITESPACE_LINE_RE = re.compile(r"[ \t]+")


class ParsedSection(BaseModel):
    """A logical section extracted from a source document."""

    anchor: str
    heading: str
    text: str
    page: int | None = None


class ParsedDocument(BaseModel):
    """Structured representation of a parsed source snapshot."""

    doc_type: DocType
    title: str
    full_text: str
    sections: list[ParsedSection] = Field(default_factory=list)


def _normalize_text(text: str) -> str:
    """Collapse excessive horizontal whitespace while preserving line breaks."""
    lines = [_WHITESPACE_LINE_RE.sub(" ", line).strip() for line in text.splitlines()]
    collapsed: list[str] = []
    prev_blank = False
    for line in lines:
        if not line:
            if not prev_blank and collapsed:
                collapsed.append("")
            prev_blank = True
        else:
            collapsed.append(line)
            prev_blank = False
    return "\n".join(collapsed).strip()


def _first_non_empty_line(text: str, default: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped:
            return stripped
    return default


def parse_pdf_bytes(data: bytes) -> ParsedDocument:
    """Extract per-page text and `page-N` anchors from PDF bytes."""
    reader = PdfReader(io.BytesIO(data))
    sections: list[ParsedSection] = []

    for idx, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        cleaned = _normalize_text(raw_text)
        sections.append(
            ParsedSection(
                anchor=f"page-{idx}",
                heading=f"Page {idx}",
                text=cleaned,
                page=idx,
            )
        )

    full_text = "\n\n".join(sec.text for sec in sections if sec.text)
    meta_title = ""
    if reader.metadata is not None and reader.metadata.title:
        meta_title = str(reader.metadata.title).strip()
    title = meta_title or _first_non_empty_line(full_text, "Untitled PDF")

    return ParsedDocument(
        doc_type="pdf",
        title=title,
        full_text=full_text,
        sections=sections,
    )


def _is_section_tag(tag: Tag) -> bool:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id.strip():
        if tag.name == "section":
            return True
        if tag_id.strip().startswith("section-"):
            return True
    return False


def _extract_tag_heading(tag: Tag, anchor: str) -> str:
    if tag.name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
        heading_text = _normalize_text(tag.get_text(" ", strip=True))
        return heading_text or anchor
    heading_tag = tag.find(["h1", "h2", "h3", "h4", "h5", "h6"])
    if isinstance(heading_tag, Tag):
        heading_text = _normalize_text(heading_tag.get_text(" ", strip=True))
        if heading_text:
            return heading_text
    return anchor


def parse_html_bytes(data: bytes) -> ParsedDocument:
    """Extract text and section anchors from HTML bytes, stripping scripts/styles."""
    soup = BeautifulSoup(data, "html.parser")
    for noise in soup(["script", "style", "noscript"]):
        noise.decompose()

    title_text = ""
    if soup.title is not None:
        title_text = _normalize_text(soup.title.get_text(" ", strip=True))
    if not title_text:
        h1 = soup.find("h1")
        if isinstance(h1, Tag):
            title_text = _normalize_text(h1.get_text(" ", strip=True))
    if not title_text:
        title_text = "Untitled HTML"

    candidate_tags: list[Tag] = soup.find_all(_is_section_tag)
    seen_ids: set[str] = set()
    sections: list[ParsedSection] = []

    for tag in candidate_tags:
        raw_id = tag.get("id")
        if not isinstance(raw_id, str):
            continue
        anchor = raw_id.strip()
        if not anchor or anchor in seen_ids:
            continue
        # Skip nested section tags whose ancestor was already captured
        if any(
            isinstance((pid := parent.get("id")), str) and pid.strip() in seen_ids
            for parent in tag.parents
        ):
            continue
        seen_ids.add(anchor)
        heading = _extract_tag_heading(tag, anchor)
        text = _normalize_text(tag.get_text("\n", strip=True))
        sections.append(ParsedSection(anchor=anchor, heading=heading, text=text))

    full_text = _normalize_text(soup.get_text("\n", strip=True))
    if not sections and full_text:
        sections.append(ParsedSection(anchor="document", heading=title_text, text=full_text))

    return ParsedDocument(
        doc_type="html",
        title=title_text,
        full_text=full_text,
        sections=sections,
    )


def parse_rfc_txt(data: bytes) -> ParsedDocument:
    """Parse plain-text RFCs by splitting on numbered section headers (`1. ...`, `2.1. ...`)."""
    raw = data.decode("utf-8", errors="replace")
    full_text = _normalize_text(raw)
    title = _first_non_empty_line(full_text, "Untitled RFC")

    sections: list[ParsedSection] = []
    current_anchor: str | None = None
    current_heading: str | None = None
    current_lines: list[str] = []

    def _flush() -> None:
        if current_anchor is not None and current_heading is not None:
            body = _normalize_text("\n".join(current_lines))
            sections.append(
                ParsedSection(
                    anchor=current_anchor,
                    heading=current_heading,
                    text=body,
                )
            )

    for line in raw.splitlines():
        stripped = line.strip()
        match = _RFC_HEADER_RE.match(stripped)
        if match:
            _flush()
            sec_num = match.group(1).rstrip(".")
            current_anchor = f"section-{sec_num}"
            current_heading = stripped
            current_lines = []
        elif current_anchor is not None:
            current_lines.append(line)

    _flush()

    if not sections and full_text:
        sections.append(ParsedSection(anchor="document", heading=title, text=full_text))

    return ParsedDocument(
        doc_type="rfc_txt",
        title=title,
        full_text=full_text,
        sections=sections,
    )


def _format_json_value(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    return json.dumps(value, indent=2, ensure_ascii=False)


def parse_json_bytes(data: bytes, *, doc_type: DocType = "json") -> ParsedDocument:
    """Parse JSON bytes into a structured `ParsedDocument`."""
    raw = data.decode("utf-8", errors="replace")
    parsed: object = json.loads(raw)
    full_text = json.dumps(parsed, indent=2, ensure_ascii=False)
    sections: list[ParsedSection] = []

    if isinstance(parsed, dict):
        obj = cast(dict[str, object], parsed)
        title_val = obj.get("title") or obj.get("name") or obj.get("tag_name") or obj.get("id")
        title = str(title_val).strip() if title_val else "JSON Document"
        for key, value in obj.items():
            sections.append(
                ParsedSection(
                    anchor=str(key),
                    heading=str(key),
                    text=_format_json_value(value),
                )
            )
    elif isinstance(parsed, list):
        items = cast(list[object], parsed)
        title = "JSON Array"
        for idx, item in enumerate(items):
            sections.append(
                ParsedSection(
                    anchor=f"item-{idx}",
                    heading=f"Item {idx}",
                    text=_format_json_value(item),
                )
            )
    else:
        title = "JSON Value"
        sections.append(
            ParsedSection(
                anchor="root",
                heading="root",
                text=_format_json_value(parsed),
            )
        )

    return ParsedDocument(
        doc_type=doc_type,
        title=title,
        full_text=full_text,
        sections=sections,
    )


def _parse_markdown_bytes(data: bytes, *, doc_type: DocType = "markdown") -> ParsedDocument:
    raw = data.decode("utf-8", errors="replace")
    full_text = _normalize_text(raw)
    title = _first_non_empty_line(full_text, "Untitled Markdown").lstrip("#").strip() or "Untitled"

    sections: list[ParsedSection] = []
    current_anchor: str | None = None
    current_heading: str | None = None
    current_lines: list[str] = []

    def _flush() -> None:
        if current_anchor is not None and current_heading is not None:
            sections.append(
                ParsedSection(
                    anchor=current_anchor,
                    heading=current_heading,
                    text=_normalize_text("\n".join(current_lines)),
                )
            )

    for idx, line in enumerate(raw.splitlines(), start=1):
        match = _MD_HEADER_RE.match(line.strip())
        if match:
            _flush()
            heading_text = match.group(2).strip()
            slug = re.sub(r"[^a-z0-9]+", "-", heading_text.lower()).strip("-") or f"sec-{idx}"
            current_anchor = slug
            current_heading = heading_text
            current_lines = []
        elif current_anchor is not None:
            current_lines.append(line)

    _flush()
    if not sections and full_text:
        sections.append(ParsedSection(anchor="document", heading=title, text=full_text))

    return ParsedDocument(
        doc_type=doc_type,
        title=title,
        full_text=full_text,
        sections=sections,
    )


def parse_snapshot(data: bytes, doc_type: DocType) -> ParsedDocument:
    """Dispatch raw snapshot bytes to the appropriate parser for `doc_type`."""
    if doc_type == "pdf":
        return parse_pdf_bytes(data)
    if doc_type == "html":
        return parse_html_bytes(data)
    if doc_type == "rfc_txt":
        return parse_rfc_txt(data)
    if doc_type == "json":
        return parse_json_bytes(data)
    if doc_type == "markdown":
        return _parse_markdown_bytes(data, doc_type="markdown")
    if doc_type == "github_release":
        try:
            return parse_json_bytes(data, doc_type="github_release")
        except json.JSONDecodeError:
            return _parse_markdown_bytes(data, doc_type="github_release")
    raise ValueError(f"Unsupported doc_type: {doc_type}")
