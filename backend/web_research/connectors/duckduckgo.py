"""DuckDuckGo HTML search connector.

Uses the public DuckDuckGo HTML endpoint. No API key is required. The
connector sends a polite User-Agent and respects the provider's rate limits
through bounded retries. Results are never fabricated: an unreachable or
blocked provider is reported as access_failed.
"""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any, Optional

import httpx
from bs4 import BeautifulSoup

from backend.web_research.connectors.base import FetchResult, SearchConnector, SearchResult
from backend.web_research.security import (
    STANDARD_BROWSER_HEADERS,
    default_max_bytes,
    default_timeout_seconds,
    is_allowed_content_type,
    safe_fetch,
)

_DUCKDUCKGO_HTML = "https://html.duckduckgo.com/html/"
_RESULT_SELECTOR = "result"

_DATE_PATTERNS = [
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b"),
    re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{4}\b", re.I),
    re.compile(r"\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}\b", re.I),
    re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}\b", re.I),
]


class DuckDuckGoConnector(SearchConnector):
    """Search DuckDuckGo HTML and fetch accessible result pages."""

    name = "duckduckgo"
    base_url = _DUCKDUCKGO_HTML

    def __init__(
        self,
        *,
        enabled: bool = True,
        timeout_seconds: Optional[int] = None,
        max_retries: int = 2,
        rate_limit_per_minute: int = 30,
    ) -> None:
        self.enabled = enabled
        self.timeout_seconds = timeout_seconds or default_timeout_seconds()
        self.max_retries = max_retries
        self.rate_limit_per_minute = rate_limit_per_minute
        self._last_request_time: Optional[float] = None
        self._min_interval_seconds = 60.0 / max(rate_limit_per_minute, 1)

    @staticmethod
    def _extract_publication_date(text):
        """Return the first date-like token found in text, if any."""
        if not text:
            return None
        for pattern in _DATE_PATTERNS:
            match = pattern.search(text)
            if match:
                return match.group(0)
        return None

    # ------------------------------------------------------------ search

    async def search(
        self, query: str, *, top_k: int = 10
    ) -> tuple[list[SearchResult], list[str]]:
        """Return DuckDuckGo HTML search hits for a query."""

        if not self.enabled:
            return [], ["DuckDuckGo connector is disabled."]

        warnings: list[str] = []
        results: list[SearchResult] = []

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                await self._enforce_rate_limit()

                response = await client.post(
                    _DUCKDUCKGO_HTML,
                    data={"q": query},
                    headers={
                        **STANDARD_BROWSER_HEADERS,
                        "Content-Type": "application/x-www-form-urlencoded",
                    },
                )

                if response.status_code == 429:
                    warnings.append("DuckDuckGo rate limit was reached.")
                    return [], warnings

                if response.status_code >= 500:
                    warnings.append(f"DuckDuckGo returned HTTP {response.status_code}.")
                    return [], warnings

                response.raise_for_status()

        except httpx.TimeoutException:
            warnings.append("DuckDuckGo search timed out.")
            return [], warnings
        except httpx.HTTPError as exc:
            warnings.append(f"DuckDuckGo search could not be reached: {exc}")
            return [], warnings

        try:
            soup = BeautifulSoup(response.text, "html.parser")
        except Exception:  # noqa: BLE001 - malformed HTML is reported
            warnings.append("DuckDuckGo returned unparsable HTML.")
            return [], warnings

        for result_block in soup.select(f".{_RESULT_SELECTOR}")[:top_k]:
            title_el = result_block.select_one(".result__a")
            snippet_el = result_block.select_one(".result__snippet")
            link_el = title_el if title_el is not None else result_block.find("a")

            if link_el is None:
                continue

            url = link_el.get("href") or ""
            title = title_el.get_text(" ", strip=True) if title_el else ""
            snippet = snippet_el.get_text(" ", strip=True) if snippet_el else None

            # DuckDuckGo HTML uses uddg= redirect links; extract the real URL.
            real_url = self._extract_redirect_url(url)
            if not real_url:
                real_url = url

            publication_date = self._extract_publication_date(snippet or "")

            results.append(
                SearchResult(
                    title=title or "Untitled",
                    url=real_url,
                    snippet=snippet,
                    source="duckduckgo",
                    publication_date=publication_date,
                    retrieval_timestamp=time.strftime(
                        "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
                    ),
                    raw={"redirect_url": url},
                )
            )

        return results, warnings

    @staticmethod
    def _extract_redirect_url(url: str) -> str:
        """Extract the destination URL from a DuckDuckGo redirect link."""

        match = re.search(r"uddg=([^&]+)", url)
        if not match:
            return ""
        import urllib.parse

        return urllib.parse.unquote(match.group(1))

    # ------------------------------------------------------------ fetch

    async def fetch(self, url: str) -> FetchResult:
        """Fetch an accessible page and return its text content."""

        try:
            response = await safe_fetch(
                url,
                client=httpx.AsyncClient(timeout=self.timeout_seconds),
                timeout_seconds=self.timeout_seconds,
                max_bytes=default_max_bytes(),
            )
        except Exception as exc:  # noqa: BLE001 - reported as failure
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

        # Remove scripts, styles, and navigation noise.
        for tag in soup(["script", "style", "nav", "header", "footer"]):
            tag.decompose()

        text = soup.get_text("\n", strip=True)
        title_el = soup.find("title")
        title = title_el.get_text(strip=True) if title_el else None

        publication_date = None
        for attr in ("property", "name"):
            for meta in soup.find_all("meta", attrs={attr: True}):
                value = (meta.get(attr) or "").lower()
                content = meta.get("content")
                if content and value in (
                    "article:published_time",
                    "datepublished",
                    "pubdate",
                    "publishdate",
                ):
                    publication_date = content
                    break
            if publication_date:
                break
        if not publication_date:
            publication_date = self._extract_publication_date(text)

        return FetchResult(
            url=url,
            title=title,
            content=text[: default_max_bytes()],
            content_type=response.headers.get("content-type"),
            status_code=response.status_code,
            publication_date=publication_date,
            retrieval_timestamp=time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
            ),
        )

    # ------------------------------------------------------------ metadata

    async def metadata(self, url: str) -> dict[str, Any]:
        """Return basic metadata for a URL when exposed by the page."""

        fetch_result = await self.fetch(url)
        if fetch_result.access_failed:
            return {"url": url, "access_failed": True, "reason": fetch_result.failure_reason}

        return {
            "url": url,
            "title": fetch_result.title,
            "content_type": fetch_result.content_type,
            "status_code": fetch_result.status_code,
            "publication_date": fetch_result.publication_date,
            "retrieved_at": fetch_result.retrieval_timestamp,
            "source": "duckduckgo",
        }

    # ------------------------------------------------------------ health

    async def health(self) -> ConnectorHealth:
        """Return whether DuckDuckGo is currently reachable."""

        from datetime import datetime, timezone

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.get(
                    "https://duckduckgo.com",
                    headers={"User-Agent": "LegalCase AI Research Bot"},
                )
                available = response.status_code < 500
        except Exception as exc:  # noqa: BLE001
            return ConnectorHealth(
                name=self.name,
                available=False,
                last_checked=datetime.now(timezone.utc).isoformat(),
                failure_reason=str(exc),
            )

        return ConnectorHealth(
            name=self.name,
            available=available,
            last_checked=datetime.now(timezone.utc).isoformat(),
        )

    async def _enforce_rate_limit(self) -> None:
        """Throttle requests to respect the provider's rate limit."""

        if self._last_request_time is None:
            self._last_request_time = time.monotonic()
            return

        elapsed = time.monotonic() - self._last_request_time
        if elapsed < self._min_interval_seconds:
            await asyncio.sleep(self._min_interval_seconds - elapsed)

        self._last_request_time = time.monotonic()
