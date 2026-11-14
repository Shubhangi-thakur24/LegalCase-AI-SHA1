"""Supreme Court of India connector for judgment retrieval.

Retrieves judgments from sci.gov.in using permitted page retrieval. No API
key is required. Results are never fabricated.
"""

from __future__ import annotations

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

_SCI_SEARCH = "https://main.sci.gov.in/supremecourt/jdisp/Jdispmain.php"


class SupremeCourtConnector(SearchConnector):
    """Search Supreme Court of India judgments."""

    name = "supreme_court"
    base_url = "https://main.sci.gov.in"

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
                params = {"query": query}
                response = await client.get(
                    _SCI_SEARCH,
                    params=params,
                    headers=STANDARD_BROWSER_HEADERS,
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

        for link in soup.find_all("a", href=True)[: top_k * 3]:
            href = link.get("href", "")
            text = link.get_text(" ", strip=True)
            if not text or not href:
                continue

            full_url = href if href.startswith("http") else f"https://main.sci.gov.in{href}"

            results.append(
                SearchResult(
                    title=text or "Untitled",
                    url=full_url,
                    snippet=None,
                    source="supreme_court",
                    retrieval_timestamp=time.strftime(
                        "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
                    ),
                    raw={},
                )
            )

            if len(results) >= top_k:
                break

        return results, warnings

    async def fetch(self, url: str) -> FetchResult:
        """Fetch a Supreme Court page and return its text content."""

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

        return FetchResult(
            url=url,
            title=title,
            content=text[: default_max_bytes()],
            content_type=response.headers.get("content-type"),
            status_code=response.status_code,
            retrieval_timestamp=time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
            ),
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
                    "https://main.sci.gov.in",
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
