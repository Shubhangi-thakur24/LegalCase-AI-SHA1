"""Supreme Court of India connector for judgment retrieval.

Retrieves judgments from sci.gov.in using permitted page retrieval. No API
key is required. Results are never fabricated.
"""

from __future__ import annotations

import re
import time
from typing import Any, Optional

import httpx
from bs4 import BeautifulSoup

from backend.web_research.connectors.base import ConnectorHealth, FetchResult, SearchConnector, SearchResult
from backend.web_research.security import (
    STANDARD_BROWSER_HEADERS,
    default_max_bytes,
    default_timeout_seconds,
    safe_fetch,
)

_SCI_SEARCH = "https://www.sci.gov.in/?s="

_DATE_META_ATTRS = (
    {"name": "citation_publication_date"},
    {"name": "date"},
    {"name": "publication_date"},
    {"property": "article:published_time"},
)

_DATE_RE = re.compile(r"\b\d{1,2}[-/]\d{1,2}[-/]\d{4}\b|\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b")


def _extract_publication_date(element) -> Optional[str]:
    """Extract a publication date from an HTML element where possible."""
    for attrs in _DATE_META_ATTRS:
        el = element.find("meta", attrs=attrs)
        if el is not None and el.get("content"):
            return str(el.get("content")).strip()

    time_el = element.find("time")
    if time_el is not None:
        dt = time_el.get("datetime") or time_el.get_text(" ", strip=True)
        if dt:
            return dt.strip()

    for el in element.find_all(class_=lambda c: bool(c) and "date" in " ".join(c)):
        text = el.get_text(" ", strip=True)
        if text:
            return text

    match = _DATE_RE.search(element.get_text(" ", strip=True))
    if match:
        return match.group(0)

    return None


class SupremeCourtConnector(SearchConnector):
    """Search Supreme Court of India judgments."""

    name = "supreme_court"
    base_url = "https://www.sci.gov.in"

    def __init__(
        self,
        *,
        enabled: bool = True,
        timeout_seconds: Optional[int] = None,
    ) -> None:
        self.enabled = enabled
        self.timeout_seconds = timeout_seconds or default_timeout_seconds()

    async def search(
        self, query: str, *, top_k: int = 10
    ) -> tuple[list[SearchResult], list[str]]:
        """Return Supreme Court judgment search hits for a query."""

        if not self.enabled:
            return [], ["Supreme Court connector is disabled."]

        warnings: list[str] = []
        results: list[SearchResult] = []

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.get(
                    _SCI_SEARCH,
                    params={"s": query},
                    headers=STANDARD_BROWSER_HEADERS,
                    follow_redirects=True,
                )

                if response.status_code == 429:
                    warnings.append("Supreme Court rate limit was reached.")
                    return [], warnings

                if response.status_code >= 500:
                    warnings.append(f"Supreme Court returned HTTP {response.status_code}.")
                    return [], warnings

                response.raise_for_status()

        except httpx.TimeoutException:
            warnings.append("Supreme Court search timed out.")
            return [], warnings
        except httpx.HTTPError as exc:  # noqa: BLE001
            warnings.append(f"Supreme Court search could not be reached: {exc}")
            return [], warnings

        try:
            soup = BeautifulSoup(response.text, "html.parser")
        except Exception:  # noqa: BLE001
            warnings.append("Supreme Court returned unparsable HTML.")
            return [], warnings

        main_container = soup.find("main") or soup.find(id="main") or soup
        for nav in main_container.find_all(["nav", "header", "footer"]):
            nav.decompose()

        for link in main_container.find_all("a", href=True)[: top_k * 5]:
            href = link.get("href", "").strip()
            text = link.get_text(" ", strip=True)
            if not text or not href or href.startswith("#") or href.startswith("javascript:"):
                continue
            if len(text) < 6 or any(skip in href.lower() for skip in ("/hi/", "/wp-login", "skipcontent", "screen-reader")):
                continue
            if not any(tok in href.lower() for tok in ("/document/", "/judgment", ".pdf", "s3waas.gov.in")):
                continue

            full_url = href if href.startswith("http") else f"https://www.sci.gov.in{href if href.startswith('/') else '/' + href}"

            container = link.parent or link
            publication_date = _extract_publication_date(container)

            results.append(
                SearchResult(
                    title=text or "Untitled",
                    url=full_url,
                    snippet=None,
                    source="supreme_court",
                    retrieval_timestamp=time.strftime(
                        "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
                    ),
                    publication_date=publication_date,
                    raw={},
                )
            )

            if len(results) >= top_k:
                break

        return results, warnings

    async def fetch(self, url: str) -> FetchResult:
        """Fetch a Supreme Court page and return its text content."""

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await safe_fetch(
                    url,
                    client=client,
                    allowed_hosts={"main.sci.gov.in", "sci.gov.in", "www.sci.gov.in", "cdnbbsr.s3waas.gov.in", "cdn.s3waas.gov.in", "api.sci.gov.in"},
                    timeout_seconds=self.timeout_seconds,
                    max_bytes=default_max_bytes(),
                )
        except Exception as exc:  # noqa: BLE001
            return FetchResult(
                url=url,
                access_failed=True,
                failure_reason=str(exc),
                retrieval_timestamp=time.strftime(
                    "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
                ),
            )

        try:
            soup = BeautifulSoup(response.text, "html.parser")
        except Exception:  # noqa: BLE001
            return FetchResult(
                url=url,
                content=response.text[: default_max_bytes()],
                content_type=response.headers.get("content-type"),
                status_code=response.status_code,
                retrieval_timestamp=time.strftime(
                    "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
                ),
            )

        publication_date = _extract_publication_date(soup)

        for tag in soup(["script", "style", "nav", "header", "footer"]):
            tag.decompose()

        text = soup.get_text("\n", strip=True)
        title_el = soup.find("title")
        title = title_el.get_text(strip=True) if title_el else None

        return FetchResult(
            url=url,
            title=title,
            content=text[: default_max_bytes()],
            content_type=response.headers.get("content-type"),
            status_code=response.status_code,
            retrieval_timestamp=time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
            ),
            publication_date=publication_date,
        )

    async def metadata(self, url: str) -> dict[str, Any]:
        """Return basic metadata for a Supreme Court URL."""

        fetch_result = await self.fetch(url)
        if fetch_result.access_failed:
            return {
                "url": url,
                "access_failed": True,
                "reason": fetch_result.failure_reason,
            }

        return {
            "url": url,
            "title": fetch_result.title,
            "publication_date": fetch_result.publication_date,
            "content_type": fetch_result.content_type,
            "status_code": fetch_result.status_code,
            "retrieved_at": fetch_result.retrieval_timestamp,
            "source": "supreme_court",
        }

    async def health(self) -> ConnectorHealth:
        """Return whether the Supreme Court site is currently reachable."""

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.get(
                    "https://www.sci.gov.in",
                    headers=STANDARD_BROWSER_HEADERS,
                )
                available = response.status_code < 500
        except Exception as exc:  # noqa: BLE001
            return ConnectorHealth(
                name=self.name,
                available=False,
                last_checked=time.strftime(
                    "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
                ),
                failure_reason=str(exc),
            )

        return ConnectorHealth(
            name=self.name,
            available=available,
            last_checked=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        )
