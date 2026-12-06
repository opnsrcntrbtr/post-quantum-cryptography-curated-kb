from __future__ import annotations

import httpx
import respx

from pqc_kb.schemas import SourceRegistryEntry
from pqc_kb.watch.adapters import fetch_direct_url, poll_source


@respx.mock
def test_poll_rss_adapter() -> None:
    rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>NIST PQC</title>
        <item>
          <title>FIPS 203 Finalized</title>
          <link>https://csrc.nist.gov/pubs/fips/203/final</link>
          <pubDate>Tue, 13 Aug 2024 00:00:00 GMT</pubDate>
          <description>ML-KEM standard published.</description>
        </item>
      </channel>
    </rss>"""
    url = "https://csrc.nist.gov/rss/pqc.xml"
    _ = respx.get(url).mock(return_value=httpx.Response(200, text=rss_xml))

    src = SourceRegistryEntry(
        id="nist-rss",
        name="NIST RSS",
        tier="T1",
        domain="standards",
        adapter="rss",
        url=url,
    )
    with httpx.Client() as client:
        items = poll_source(src, client)

    assert len(items) == 1
    assert items[0].title == "FIPS 203 Finalized"
    assert items[0].priority == "urgent"


@respx.mock
def test_poll_ietf_datatracker_adapter() -> None:
    url = "https://datatracker.ietf.org/api/v1/doc/document/?limit=2"
    payload = {
        "objects": [
            {
                "name": "draft-ietf-lamps-kyber-certificates",
                "title": "Internet X.509 ML-KEM Certificates",
                "time": "2026-11-01T00:00:00Z",
                "abstract": "Certificate encoding for ML-KEM.",
            }
        ]
    }
    _ = respx.get(url).mock(return_value=httpx.Response(200, json=payload))

    src = SourceRegistryEntry(
        id="ietf-lamps",
        name="IETF LAMPS",
        tier="T1",
        domain="standards",
        adapter="ietf_datatracker",
        url=url,
    )
    with httpx.Client() as client:
        items = poll_source(src, client)

    assert len(items) == 1
    assert items[0].url == "https://datatracker.ietf.org/doc/draft-ietf-lamps-kyber-certificates/"
    assert items[0].priority == "urgent"


@respx.mock
def test_poll_github_releases_skips_drafts() -> None:
    url = "https://api.github.com/repos/open-quantum-safe/liboqs/releases"
    payload = [
        {"tag_name": "0.12.0-draft", "draft": True, "html_url": "https://example.com/draft"},
        {
            "tag_name": "0.12.0",
            "name": "liboqs 0.12.0",
            "draft": False,
            "html_url": "https://github.com/open-quantum-safe/liboqs/releases/tag/0.12.0",
            "published_at": "2026-11-15T00:00:00Z",
            "body": "ML-KEM support",
        },
    ]
    _ = respx.get(url).mock(return_value=httpx.Response(200, json=payload))

    src = SourceRegistryEntry(
        id="liboqs",
        name="liboqs",
        tier="T3",
        domain="implementations",
        adapter="github_releases",
        url=url,
    )
    with httpx.Client() as client:
        items = poll_source(src, client)

    assert len(items) == 1
    assert items[0].doc_type == "github_release"
    assert items[0].priority == "normal"


@respx.mock
def test_poll_nvd_cve_marks_critical_urgent() -> None:
    url = "https://services.nvd.nist.gov/rest/json/cves/2.0?keywordSearch=ML-KEM"
    payload = {
        "vulnerabilities": [
            {
                "cve": {
                    "id": "CVE-2026-99999",
                    "published": "2026-12-01T00:00:00Z",
                    "descriptions": [{"lang": "en", "value": "Critical timing side-channel"}],
                    "metrics": {
                        "cvssMetricV31": [
                            {"cvssData": {"baseScore": 9.8, "baseSeverity": "CRITICAL"}}
                        ]
                    },
                }
            }
        ]
    }
    _ = respx.get(url).mock(return_value=httpx.Response(200, json=payload))

    src = SourceRegistryEntry(
        id="nvd-pqc",
        name="NVD PQC",
        tier="T3",
        domain="vulnerabilities",
        adapter="nvd_cve",
        url=url,
    )
    with httpx.Client() as client:
        items = poll_source(src, client)

    assert len(items) == 1
    assert items[0].priority == "urgent"


@respx.mock
def test_fetch_direct_url_extracts_html_title() -> None:
    url = "https://example.org/pqc-note"
    _ = respx.get(url).mock(
        return_value=httpx.Response(
            200,
            text="<html><head><title>PQC Migration Note</title></head><body>ok</body></html>",
            headers={"content-type": "text/html"},
        )
    )
    with httpx.Client() as client:
        cand = fetch_direct_url(url, client, domain="migration", tier="T4")

    assert cand.title == "PQC Migration Note"
    assert cand.doc_type == "html"
    assert cand.domain == "migration"
    assert cand.raw_bytes is not None
