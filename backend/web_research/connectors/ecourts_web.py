"""eCourts web connector for public case status and order retrieval.

Retrieves case status and order information from ecourts.gov.in using
permitted page retrieval. This is separate from the existing eCourtsIndia
Partner API client. No API key is required. Results are never fabricated.
"""

from __future__ import annotations

import re
import time
from typing import Any, Optional

import httpx
from bs4 import BeautifulSoup

from backend.web_research.connectors.base import ConnectorHealth, FetchResult, SearchConnector, SearchResult
from backend.web_research.security import default_max_bytes, default_timeout_seconds, safe_fetch

_ECOURTS_SEARCH = "https://services.ecourts.gov.in/ecourtindia_v2/"

_DATE_PATTERNS = [
    re.compile(r"\b(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\b"),
    re.compile(r"\b(\d{4}[-/]\d{1,2}[-/]\d{1,2})\b"),
    re.compile(r"\b(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{2,4})\b", re.IGNORECASE),
    re.compile(r"\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{2,4})\b", re.IGNORECASE),
]


def _extract_date_from_text(text: str) -> Optional[str]:
    """Extract a date string from text using common patterns."""
    for pattern in _DATE_PATTERNS:
        match = pattern.search(text)
        if match:
            return match.group(1)
    return None


def _extract_date_from_element(element: BeautifulSoup) -> Optional[str]:
    """Extract date from an element and its surrounding context."""
    text = element.get_text(" ", strip=True)
    date = _extract_date_from_text(text)
    if date:
        return date

    for sibling in element.find_previous_siblings():
        text = sibling.get_text(" ", strip=True)
        date = _extract_date_from_text(text)
        if date:
            return date

    for sibling in element.find_next_siblings():
        text = sibling.get_text(" ", strip=True)
        date = _extract_date_from_text(text)
        if date:
            return date

    parent = element.parent
    if parent:
        text = parent.get_text(" ", strip=True)
        date = _extract_date_from_text(text)
        if date:
            return date

    return None


class ECourtsWebConnector(SearchConnector):
    """Search eCourts public case status."""

    name = "ecourts_web"
    base_url = "https://services.ecourts.gov.in"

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
        """Return eCourts public case search hits for a query.

        Note: services.ecourts.gov.in requires session cookies and CAPTCHA
        tokens for automated access. This connector returns an appropriate
        warning instead of attempting to bypass protections.
        """

        if not self.enabled:
            return [], ["eCourts web connector is disabled."]

        # The public eCourts portal requires session + CAPTCHA; plain GET fails.
        # Return a clear warning instead of silently failing.
        return [], [
            "eCourts public portal (services.ecourts.gov.in) requires CAPTCHA "
            "and session authentication. Use the Partner API (ecourtsindia.com) "
            "for programmatic access, or solve CAPTCHA manually in browser."
        ]

    async def fetch(self, url: str) -> FetchResult:
        """Fetch an eCourts page and return its text content."""

        try:
            response = await safe_fetch(
                url,
                client=httpx.AsyncClient(timeout=self.timeout_seconds),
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

        for tag in soup(["script", "style", "nav", "header", "footer"]):
            tag.decompose()

        text = soup.get_text("\n", strip=True)
        title_el = soup.find("title")
        title = title_el.get_text(strip=True) if title_el else None

        publication_date = None
        time_el = soup.find("time")
        if time_el and time_el.get("datetime"):
            publication_date = time_el["datetime"]
        elif time_el:
            publication_date = _extract_date_from_text(time_el.get_text(" ", strip=True))

        if not publication_date:
            for meta in soup.find_all("meta"):
                if meta.get("property", "").lower() in ("article:published_time", "og:published_time") or \
                   meta.get("name", "").lower() in ("publication_date", "date", "pubdate"):
                    publication_date = meta.get("content")
                    break

        if not publication_date:
            for selector in [".date", ".published", ".publication-date", ".order-date", "[class*='date']"]:
                el = soup.select_one(selector)
                if el:
                    publication_date = _extract_date_from_text(el.get_text(" ", strip=True))
                    if publication_date:
                        break

        if not publication_date:
            publication_date = _extract_date_from_text(text[:5000])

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
        """Return basic metadata for an eCourts URL."""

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
            "content_type": fetch_result.content_type,
            "status_code": fetch_result.status_code,
            "retrieved_at": fetch_result.retrieval_timestamp,
            "publication_date": fetch_result.publication_date,
            "source": "ecourts_web",
        }

    async def health(self) -> ConnectorHealth:
        """Return whether eCourts web is currently reachable.

        Note: The public portal requires CAPTCHA; this checks basic
        connectivity but does not validate search capability.
        """

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.get(
                    "https://services.ecourts.gov.in",
                    headers={"User-Agent": "LegalCase AI Research Bot"},
                )
                # Portal may return 200 but require CAPTCHA for searches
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
            details="Public search requires CAPTCHA; use Partner API for automation."
        )
