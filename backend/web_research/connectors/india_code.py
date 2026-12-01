"""India Code connector for statutory text retrieval.

Retrieves act and section text from indiacode.nic.in using permitted page
retrieval. No API key is required. Results are never fabricated.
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

_INDIACODE_SEARCH = "https://www.indiacode.nic.in/handle/123456789/1362"

_MONTHS = (
    "(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    "Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|"
    "Dec(?:ember)?)"
)

_DATE_RE = re.compile(
    rf"\b\d{{4}}[-/]\d{{1,2}}[-/]\d{{1,2}}\b"
    rf"|\b\d{{1,2}}[-/]\d{{1,2}}[-/]\d{{2,4}}\b"
    rf"|\b{_MONTHS}\.? \d{{1,2}},? \d{{4}}\b"
    rf"|\b\d{{1,2}} {_MONTHS} \d{{4}}\b",
    re.IGNORECASE,
)


class IndiaCodeConnector(SearchConnector):
    """Search India Code for acts and sections."""

    name = "indiacode"
    base_url = "https://indiacode.nic.in"

    def __init__(
        self,
        *,
        enabled: bool = True,
        timeout_seconds: Optional[int] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.enabled = enabled
        self.timeout_seconds = timeout_seconds or default_timeout_seconds()
        self._transport = transport

    async def search(
        self, query: str, *, top_k: int = 10
    ) -> tuple[list[SearchResult], list[str]]:
        """Return India Code search hits for a query."""

        if not self.enabled:
            return [], ["India Code connector is disabled."]

        warnings: list[str] = []
        results: list[SearchResult] = []

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self._transport,
                follow_redirects=True,
            ) as client:
                response = await client.get(
                    _INDIACODE_SEARCH,
                    params={"query": query},
                    headers=STANDARD_BROWSER_HEADERS,
                )

                if response.status_code == 429:
                    warnings.append("India Code rate limit was reached.")
                    return [], warnings

                if response.status_code >= 500:
                    warnings.append(f"India Code returned HTTP {response.status_code}.")
                    return [], warnings

                response.raise_for_status()

        except httpx.TimeoutException:
            warnings.append("India Code search timed out.")
            return [], warnings
        except httpx.HTTPError as exc:  # noqa: BLE001
            warnings.append(f"India Code search could not be reached: {exc}")
            return [], warnings

        try:
            results = self.parse_search_html(response.text, top_k=top_k)
        except Exception:  # noqa: BLE001
            warnings.append("India Code returned unparsable HTML.")
            return [], warnings

        return results, warnings

    def _date_from_cells(self, cells) -> Optional[str]:
        """Return the first date-like string found in a sequence of table cells."""
        for cell in cells:
            match = _DATE_RE.search(cell.get_text(" ", strip=True))
            if match:
                return match.group(0)
        return None

    def parse_search_html(
        self, html: str, *, top_k: int = 10
    ) -> list[SearchResult]:
        """Parse India Code HTML and extract search hits with snippets."""
        results: list[SearchResult] = []
        soup = BeautifulSoup(html, "html.parser")

        # Table rows or item containers
        rows = soup.find_all("tr")
        if rows:
            for row in rows:
                link = row.find("a", href=True)
                if not link:
                    continue
                href = link.get("href", "")
                if "/handle/" not in href and "/show-data" not in href:
                    continue
                text = link.get_text(" ", strip=True)
                if not text:
                    continue

                full_url = href if href.startswith("http") else f"https://indiacode.nic.in{href}"
                # Get any descriptive text in other cells
                cells = row.find_all("td")
                desc = None
                if len(cells) > 1:
                    desc_texts = [c.get_text(" ", strip=True) for c in cells[1:] if c.get_text(" ", strip=True)]
                    if desc_texts:
                        desc = " — ".join(desc_texts)[:300]

                publication_date = self._date_from_cells(cells)

                results.append(
                    SearchResult(
                        title=text,
                        url=full_url,
                        snippet=desc or f"Statutory provision / Act text from India Code repository: {text}",
                        source="indiacode",
                        retrieval_timestamp=time.strftime(
                            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
                        ),
                        publication_date=publication_date,
                        raw={"authority": "Ministry of Law and Justice"},
                    )
                )
                if len(results) >= top_k:
                    break

        if not results:
            for link in soup.find_all("a", href=True)[: top_k * 3]:
                href = link.get("href", "")
                text = link.get_text(" ", strip=True)
                if not text or not href or len(text) < 3:
                    continue
                if "/handle/" not in href and "/show-data" not in href:
                    continue

                full_url = href if href.startswith("http") else f"https://indiacode.nic.in{href}"
                results.append(
                    SearchResult(
                        title=text,
                        url=full_url,
                        snippet=f"Statutory provision / Act from India Code: {text}",
                        source="indiacode",
                        retrieval_timestamp=time.strftime(
                            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
                        ),
                        publication_date=None,
                        raw={"authority": "Ministry of Law and Justice"},
                    )
                )
                if len(results) >= top_k:
                    break

        return results

    def parse_document_html(
        self, html: str
    ) -> tuple[Optional[str], str, Optional[str]]:
        """Parse India Code statutory text, title, and publication date."""
        try:
            soup = BeautifulSoup(html, "html.parser")
        except Exception:
            return None, html[: default_max_bytes()], None

        for tag in soup(["script", "style", "nav", "header", "footer"]):
            tag.decompose()

        publication_date = None
        for el in soup.find_all("meta"):
            name = (el.get("name") or el.get("property") or "").strip().lower()
            if "date" in name or "published" in name:
                content = el.get("content") or el.get("value")
                if content:
                    publication_date = content.strip()
                    break
        if not publication_date:
            publication_date = self._date_from_cells(soup.find_all(["td", "th"]))

        text = soup.get_text("\n", strip=True)
        title_el = soup.find("title")
        title = title_el.get_text(strip=True) if title_el else None
        return title, text[: default_max_bytes()], publication_date

    async def fetch(self, url: str) -> FetchResult:
        """Fetch an India Code page and return its text content."""

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self._transport,
                follow_redirects=True,
            ) as client:
                response = await safe_fetch(
                    url,
                    client=client,
                    allowed_hosts={"indiacode.nic.in", "www.indiacode.nic.in"},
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

        title, text, publication_date = self.parse_document_html(response.text)

        return FetchResult(
            url=url,
            title=title,
            content=text,
            content_type=response.headers.get("content-type"),
            status_code=response.status_code,
            retrieval_timestamp=time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
            ),
            publication_date=publication_date,
        )

    async def metadata(self, url: str) -> dict[str, Any]:
        """Return basic metadata for an India Code URL."""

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
            "source": "indiacode",
        }

    async def health(self) -> ConnectorHealth:
        """Return whether India Code is currently reachable."""

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.get(
                    "https://indiacode.nic.in",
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
