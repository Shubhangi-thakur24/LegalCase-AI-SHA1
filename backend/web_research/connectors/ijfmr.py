"""IJFMR connector for open-access legal research papers.

IJFMR (International Journal For Multidisciplinary Research, ijfmr.com)
publishes open-access peer-reviewed papers including law and legal research.
Paper listing pages and individual paper pages are accessible without an API
key. PDFs are available but the fetch tool does not support PDF content
type, so we index the HTML abstract page content.
"""

from __future__ import annotations

import re
import time
from typing import Any, Optional

import httpx
from bs4 import BeautifulSoup

from backend.web_research.connectors.base import (
    ConnectorHealth,
    FetchResult,
    SearchConnector,
    SearchResult,
)
from backend.web_research.security import default_max_bytes, default_timeout_seconds, safe_fetch

_IJFMR_ARCHIVE = "https://ijfmr.com/publication-archive.php"
_IJFMR_PAPER = "https://ijfmr.com/research-paper.php?id={paper_id}"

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


class IJFMRConnector(SearchConnector):
    """Search and fetch open-access research papers from IJFMR."""

    name = "ijfmr"
    base_url = "https://ijfmr.com"

    def __init__(
        self,
        *,
        enabled: bool = True,
        timeout_seconds: Optional[int] = None,
    ) -> None:
        self.enabled = enabled
        self.timeout_seconds = timeout_seconds or default_timeout_seconds()

    # ------------------------------------------------------------ search

    async def search(
        self, query: str, *, top_k: int = 10
    ) -> tuple[list[SearchResult], list[str]]:
        """Return IJFMR paper hits matching a query.

        IJFMR does not expose a full-text search endpoint, so we scan the
        publication archive pages for matching titles. This is a best-effort
        discovery mechanism: results are limited to what the archive lists.
        """

        if not self.enabled:
            return [], ["IJFMR connector is disabled."]

        warnings: list[str] = []
        results: list[SearchResult] = []

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, follow_redirects=True
            ) as client:
                # Scan recent archive volumes/issues for matching papers (capped to bound latency).
                consecutive_errors = 0
                for volume in ("8", "7"):
                    for issue in ("1", "2", "3"):
                        if len(results) >= top_k or consecutive_errors >= 2:
                            break
                        try:
                            response = await client.get(
                                _IJFMR_ARCHIVE,
                                params={"volume": volume, "issue": issue},
                                headers={
                                    "Accept": "text/html, */*",
                                    "User-Agent": "LegalCase AI Research Bot (contact: legalcase-ai)",
                                },
                            )
                            if response.status_code >= 500:
                                consecutive_errors += 1
                                continue
                            response.raise_for_status()
                            consecutive_errors = 0
                        except httpx.TimeoutException:
                            warnings.append("IJFMR search timed out.")
                            return results, warnings
                        except httpx.HTTPError:  # noqa: BLE001
                            consecutive_errors += 1
                            continue

                        try:
                            soup = BeautifulSoup(response.text, "html.parser")
                        except Exception:  # noqa: BLE001
                            continue

                        for link in soup.find_all("a", href=True):
                            href = link.get("href", "")
                            text = link.get_text(" ", strip=True)
                            if not text or not href:
                                continue

                            paper_match = re.match(
                                r"^research-paper\.php\?id=(\d+)$", href
                            )
                            if not paper_match:
                                continue

                            # Simple relevance: query terms in title.
                            query_terms = [t for t in query.lower().split() if len(t) > 2]
                            if query_terms and not any(
                                t in text.lower() for t in query_terms
                            ):
                                continue

                            paper_id = paper_match.group(1)
                            full_url = f"https://ijfmr.com/research-paper.php?id={paper_id}"

                            publication_date = _extract_date_from_element(link)

                            results.append(
                                SearchResult(
                                    title=text or f"Paper {paper_id}",
                                    url=full_url,
                                    snippet=text or f"Research Paper ID {paper_id}",
                                    source="ijfmr",
                                    retrieval_timestamp=time.strftime(
                                        "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
                                    ),
                                    publication_date=publication_date,
                                    raw={"paper_id": paper_id},
                                )
                            )

                            if len(results) >= top_k:
                                break

                        if len(results) >= top_k:
                            break

        except httpx.TimeoutException:
            warnings.append("IJFMR search timed out.")
            return [], warnings
        except httpx.HTTPError as exc:  # noqa: BLE001
            warnings.append(f"IJFMR search could not be reached: {exc}")
            return [], warnings

        return results, warnings

    # ------------------------------------------------------------ fetch

    async def fetch(self, url: str) -> FetchResult:
        """Fetch an IJFMR paper page and return its abstract/content."""

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await safe_fetch(
                    url,
                    client=client,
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
                name = (meta.get("name") or meta.get("property") or "").lower()
                if name in (
                    "citation_publication_date",
                    "dc.date",
                    "prism.publicationdate",
                    "publication_date",
                    "date",
                    "pubdate",
                ):
                    publication_date = meta.get("content")
                    break

        if not publication_date:
            for selector in [".date", ".published", ".publication-date", "[class*='date']"]:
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

    # ------------------------------------------------------------ metadata

    async def metadata(self, url: str) -> dict[str, Any]:
        """Return basic metadata for an IJFMR paper URL."""

        fetch_result = await self.fetch(url)
        if fetch_result.access_failed:
            return {
                "url": url,
                "access_failed": True,
                "reason": fetch_result.failure_reason,
            }

        paper_match = re.search(r"id=(\d+)", url)
        paper_id = paper_match.group(1) if paper_match else None

        return {
            "url": url,
            "paper_id": paper_id,
            "title": fetch_result.title,
            "content_type": fetch_result.content_type,
            "status_code": fetch_result.status_code,
            "retrieved_at": fetch_result.retrieval_timestamp,
            "publication_date": fetch_result.publication_date,
            "source": "ijfmr",
        }

    # ------------------------------------------------------------ health

    async def health(self) -> ConnectorHealth:
        """Return whether IJFMR is currently reachable."""

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.get(
                    "https://ijfmr.com/",
                    headers={"User-Agent": "LegalCase AI Research Bot"},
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
