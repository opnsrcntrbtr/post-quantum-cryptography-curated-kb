"""Source polling adapters for RSS/Atom, IETF Datatracker, arXiv, GitHub Releases, NVD, HTML."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable
from typing import Literal, cast

import feedparser
import httpx

from pqc_kb.schemas import CredibilityTier, DocType, EntryDomain, SourceRegistryEntry
from pqc_kb.watch.models import RawCandidate

_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)


def default_priority_for_tier(
    tier: CredibilityTier,
    *,
    is_critical_cve: bool = False,
) -> Literal["urgent", "normal", "watch"]:
    """Determine queue priority from credibility tier and CVE severity."""
    if is_critical_cve or tier == "T1":
        return "urgent"
    if tier == "T2":
        return "watch"
    return "normal"


def _as_str(value: object, default: str = "") -> str:
    return value if isinstance(value, str) else default


def _as_dict(value: object) -> dict[str, object]:
    if isinstance(value, dict):
        return cast(dict[str, object], value)
    return {}


def _as_list(value: object) -> list[object]:
    if isinstance(value, list):
        return cast(list[object], value)
    return []


def poll_rss(source: SourceRegistryEntry, client: httpx.Client) -> list[RawCandidate]:
    """Poll an RSS or Atom feed using `feedparser`."""
    resp = client.get(source.url, follow_redirects=True)
    _ = resp.raise_for_status()
    parse_feed = cast(Callable[[str], object], feedparser.parse)
    parsed = parse_feed(resp.text)
    entries = _as_list(getattr(parsed, "entries", []))
    candidates: list[RawCandidate] = []
    for raw_entry in entries:
        entry = _as_dict(raw_entry)
        link = _as_str(entry.get("link")) or _as_str(entry.get("id"))
        title = _as_str(entry.get("title")).strip()
        if not link or not title:
            continue
        published = _as_str(entry.get("published")) or _as_str(entry.get("updated")) or None
        summary = _as_str(entry.get("summary"))
        payload = json.dumps(
            {
                "source_id": source.id,
                "title": title,
                "link": link,
                "published": published,
                "summary": summary,
            },
            sort_keys=True,
        ).encode("utf-8")
        candidates.append(
            RawCandidate(
                source_id=source.id,
                url=link,
                title=title,
                published_at=published,
                summary=summary,
                doc_type="html",
                tier=source.tier,
                domain=source.domain,
                raw_bytes=payload,
                priority=default_priority_for_tier(source.tier),
            )
        )
    return candidates


def poll_arxiv_api(source: SourceRegistryEntry, client: httpx.Client) -> list[RawCandidate]:
    """Poll arXiv Atom API feed."""
    return poll_rss(source, client)


def poll_ietf_datatracker(source: SourceRegistryEntry, client: httpx.Client) -> list[RawCandidate]:
    """Poll IETF Datatracker JSON API (`objects[]`)."""
    resp = client.get(source.url, follow_redirects=True)
    _ = resp.raise_for_status()
    data = _as_dict(resp.json())
    objects = _as_list(data.get("objects"))
    candidates: list[RawCandidate] = []
    for raw_obj in objects:
        obj = _as_dict(raw_obj)
        name = _as_str(obj.get("name"))
        title = _as_str(obj.get("title")).strip() or name
        if not title:
            continue
        resource_uri = _as_str(obj.get("resource_uri"))
        doc_url = (
            f"https://datatracker.ietf.org/doc/{name}/"
            if name
            else f"https://datatracker.ietf.org{resource_uri}"
        )
        published = _as_str(obj.get("time")) or None
        summary = _as_str(obj.get("abstract"))
        doc_type: DocType = "rfc_txt" if name.startswith("rfc") else "json"
        raw_bytes = json.dumps(obj, sort_keys=True).encode("utf-8")
        candidates.append(
            RawCandidate(
                source_id=source.id,
                url=doc_url,
                title=title,
                published_at=published,
                summary=summary,
                doc_type=doc_type,
                tier=source.tier,
                domain=source.domain,
                raw_bytes=raw_bytes,
                priority=default_priority_for_tier(source.tier),
            )
        )
    return candidates


def poll_github_releases(source: SourceRegistryEntry, client: httpx.Client) -> list[RawCandidate]:
    """Poll GitHub Releases JSON API."""
    headers: dict[str, str] = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    resp = client.get(source.url, headers=headers, follow_redirects=True)
    _ = resp.raise_for_status()
    items = _as_list(resp.json())
    candidates: list[RawCandidate] = []
    for raw_item in items:
        item = _as_dict(raw_item)
        if item.get("draft") is True:
            continue
        html_url = _as_str(item.get("html_url"))
        tag_name = _as_str(item.get("tag_name"))
        name = _as_str(item.get("name")).strip() or tag_name
        if not html_url or not name:
            continue
        published = _as_str(item.get("published_at")) or None
        body = _as_str(item.get("body"))
        raw_bytes = json.dumps(item, sort_keys=True).encode("utf-8")
        candidates.append(
            RawCandidate(
                source_id=source.id,
                url=html_url,
                title=f"{source.name}: {name}",
                published_at=published,
                summary=body[:500],
                doc_type="github_release",
                tier=source.tier,
                domain=source.domain,
                raw_bytes=raw_bytes,
                priority=default_priority_for_tier(source.tier),
            )
        )
    return candidates


def _is_critical_nvd_cve(cve_obj: dict[str, object]) -> bool:
    metrics = _as_dict(cve_obj.get("metrics"))
    for key in ("cvssMetricV31", "cvssMetricV30", "cvssMetricV40"):
        metric_list = _as_list(metrics.get(key))
        for raw_metric in metric_list:
            metric = _as_dict(raw_metric)
            cvss_data = _as_dict(metric.get("cvssData"))
            severity = _as_str(cvss_data.get("baseSeverity")).upper()
            score = cvss_data.get("baseScore")
            if severity == "CRITICAL":
                return True
            if isinstance(score, int | float) and float(score) >= 9.0:
                return True
    return False


def poll_nvd_cve(source: SourceRegistryEntry, client: httpx.Client) -> list[RawCandidate]:
    """Poll NVD CVE 2.0 JSON API."""
    headers: dict[str, str] = {}
    api_key = os.environ.get("NVD_API_KEY", "").strip()
    if api_key:
        headers["apiKey"] = api_key

    resp = client.get(source.url, headers=headers, follow_redirects=True)
    _ = resp.raise_for_status()
    data = _as_dict(resp.json())
    vulns = _as_list(data.get("vulnerabilities"))
    candidates: list[RawCandidate] = []
    for raw_vuln in vulns:
        vuln = _as_dict(raw_vuln)
        cve = _as_dict(vuln.get("cve"))
        cve_id = _as_str(cve.get("id"))
        if not cve_id:
            continue
        descriptions = _as_list(cve.get("descriptions"))
        desc_text = ""
        for raw_desc in descriptions:
            desc = _as_dict(raw_desc)
            if _as_str(desc.get("lang")) == "en":
                desc_text = _as_str(desc.get("value"))
                break
        is_critical = _is_critical_nvd_cve(cve)
        published = _as_str(cve.get("published")) or None
        raw_bytes = json.dumps(vuln, sort_keys=True).encode("utf-8")
        candidates.append(
            RawCandidate(
                source_id=source.id,
                url=f"https://nvd.nist.gov/vuln/detail/{cve_id}",
                title=f"{cve_id}: {desc_text[:100]}" if desc_text else cve_id,
                published_at=published,
                summary=desc_text,
                doc_type="json",
                tier=source.tier,
                domain=source.domain,
                raw_bytes=raw_bytes,
                priority=default_priority_for_tier(source.tier, is_critical_cve=is_critical),
            )
        )
    return candidates


def poll_html_watch(source: SourceRegistryEntry, client: httpx.Client) -> list[RawCandidate]:
    """Fetch an HTML/PDF page and emit a snapshot candidate."""
    resp = client.get(source.url, follow_redirects=True)
    _ = resp.raise_for_status()
    content_type = resp.headers.get("content-type", "").lower()
    is_pdf = "application/pdf" in content_type or source.url.lower().endswith(".pdf")
    doc_type: DocType = "pdf" if is_pdf else "html"
    title = source.name
    if not is_pdf:
        match = _TITLE_RE.search(resp.text)
        if match:
            extracted = re.sub(r"\s+", " ", match.group(1)).strip()
            if extracted:
                title = extracted
    return [
        RawCandidate(
            source_id=source.id,
            url=str(resp.url),
            title=title,
            published_at=None,
            summary="",
            doc_type=doc_type,
            tier=source.tier,
            domain=source.domain,
            raw_bytes=resp.content,
            priority=default_priority_for_tier(source.tier),
        )
    ]


def poll_source(source: SourceRegistryEntry, client: httpx.Client) -> list[RawCandidate]:
    """Dispatch polling to the adapter configured on `source`."""
    if source.adapter == "rss":
        return poll_rss(source, client)
    if source.adapter == "arxiv_api":
        return poll_arxiv_api(source, client)
    if source.adapter == "ietf_datatracker":
        return poll_ietf_datatracker(source, client)
    if source.adapter == "github_releases":
        return poll_github_releases(source, client)
    if source.adapter == "nvd_cve":
        return poll_nvd_cve(source, client)
    return poll_html_watch(source, client)


def fetch_direct_url(
    url: str,
    client: httpx.Client,
    *,
    domain: EntryDomain = "standards",
    tier: CredibilityTier = "T2",
) -> RawCandidate:
    """Fetch an ad-hoc URL directly for on-demand watch ingestion."""
    resp = client.get(url, follow_redirects=True)
    _ = resp.raise_for_status()
    content_type = resp.headers.get("content-type", "").lower()
    is_pdf = "application/pdf" in content_type or url.lower().endswith(".pdf")
    doc_type: DocType = "pdf" if is_pdf else "html"
    title = str(resp.url)
    if not is_pdf:
        match = _TITLE_RE.search(resp.text)
        if match:
            extracted = re.sub(r"\s+", " ", match.group(1)).strip()
            if extracted:
                title = extracted
    return RawCandidate(
        source_id="on-demand-url",
        url=str(resp.url),
        title=title,
        published_at=None,
        summary="",
        doc_type=doc_type,
        tier=tier,
        domain=domain,
        raw_bytes=resp.content,
        priority=default_priority_for_tier(tier),
    )
