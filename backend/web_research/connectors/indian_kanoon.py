"""Indian Kanoon connector for judgment retrieval.

Indian Kanoon (indiankanoon.org) is an accessible search engine for Indian
law. It exposes judgment search via HTML and full document pages at
/doc/{id}/. No API key is required. Results are never fabricated.
"""

from __future__ import annotations

import os
import re
import time
from typing import Any, Optional

import httpx
from bs4 import BeautifulSoup

from backend.core.config import get_settings

from backend.web_research.connectors.base import (
    ConnectorHealth,
    FetchResult,
    SearchConnector,
    SearchResult,
)
from backend.web_research.security import (
    STANDARD_BROWSER_HEADERS,
    default_max_bytes,
    default_timeout_seconds,
    safe_fetch,
)

_INDIAN_KANOON_SEARCH = "https://indiankanoon.org/search/"
_INDIAN_KANOON_DOC = "https://indiankanoon.org/doc/{doc_id}/"
_TAG_RE = re.compile(r"<[^>]+>")


def resolve_kanoon_api_key() -> str:
    """Return configured Indian Kanoon API token, or empty string if unset."""
    settings = get_settings()
    raw = (
        getattr(settings, "kanoon_api_key", None)
        or os.getenv("KANOON_API_KEY")
        or os.getenv("INDIAN_KANOON_API_KEY")
        or ""
    ).strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in {"'", '"'}:
        raw = raw[1:-1].strip()
    return raw


def _strip_html(raw: Any) -> str:
    if not raw:
        return ""
    return re.sub(r"\s+", " ", _TAG_RE.sub(" ", str(raw))).strip()


async def search_kanoon_api(
    query: str,
    *,
    page: int = 0,
    top_k: int = 10,
    timeout_seconds: float | None = None,
) -> dict[str, Any]:
    """Query the Indian Kanoon JSON API (`POST /search/`) with Token auth."""
    api_key = resolve_kanoon_api_key()
    if not api_key:
        raise ValueError("KANOON_API_KEY is not configured.")
    settings = get_settings()
    base = (getattr(settings, "kanoon_base_url", None) or "https://api.indiankanoon.org").rstrip("/")
    timeout = float(timeout_seconds or getattr(settings, "kanoon_timeout_seconds", 30) or 30)
    async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=8.0)) as client:
        resp = await client.post(
            f"{base}/search/",
            params={"formInput": query.strip()[:500], "pagenum": max(0, int(page))},
            headers={"Authorization": f"Token {api_key}", "Accept": "application/json"},
        )
        resp.raise_for_status()
        data = resp.json()
    raw_docs = list(data.get("docs") or [])[: max(1, top_k)]
    docs: list[dict[str, Any]] = []
    for item in raw_docs:
        tid = str(item.get("tid") or item.get("docid") or "").strip()
        if not tid:
            continue
        docs.append({
            "tid": tid,
            "title": _strip_html(item.get("title")) or f"Document {tid}",
            "headline": _strip_html(item.get("headline")),
            "court": str(item.get("docsource") or "").strip() or None,
            "publishdate": str(item.get("publishdate") or "").strip() or None,
            "numcites": int(item.get("numcites") or 0),
            "numcitedby": int(item.get("numcitedby") or 0),
            "url": f"https://indiankanoon.org/doc/{tid}/",
        })
    return {"found": data.get("found"), "docs": docs}


async def fetch_kanoon_doc_api(
    doc_id: str,
    *,
    timeout_seconds: float | None = None,
) -> dict[str, Any]:
    """Fetch full judgment/statute text from Indian Kanoon JSON API (`POST /doc/{tid}/`)."""
    api_key = resolve_kanoon_api_key()
    if not api_key:
        raise ValueError("KANOON_API_KEY is not configured.")
    settings = get_settings()
    base = (getattr(settings, "kanoon_base_url", None) or "https://api.indiankanoon.org").rstrip("/")
    timeout = float(timeout_seconds or getattr(settings, "kanoon_timeout_seconds", 30) or 30)
    clean_id = str(doc_id).strip()
    async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=8.0)) as client:
        resp = await client.post(
            f"{base}/doc/{clean_id}/",
            headers={"Authorization": f"Token {api_key}", "Accept": "application/json"},
        )
        resp.raise_for_status()
        data = resp.json()
    raw_doc = str(data.get("doc") or "")
    text = BeautifulSoup(raw_doc, "html.parser").get_text("\n", strip=True) if raw_doc else ""
    return {
        "tid": clean_id,
        "title": _strip_html(data.get("title")) or f"Judgment {clean_id}",
        "text": text[: default_max_bytes()],
        "court": str(data.get("docsource") or "").strip() or None,
        "publishdate": str(data.get("publishdate") or "").strip() or None,
        "numcites": int(data.get("numcites") or 0),
        "numcitedby": int(data.get("numcitedby") or 0),
        "url": f"https://indiankanoon.org/doc/{clean_id}/",
    }


class IndianKanoonConnector(SearchConnector):
    """Search and fetch judgments from Indian Kanoon."""

    name = "indian_kanoon"
    base_url = "https://indiankanoon.org"

    def __init__(
        self,
        *,
        enabled: bool = True,
        timeout_seconds: Optional[int] = None,
        max_retries: int = 2,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.enabled = enabled
        self.timeout_seconds = timeout_seconds or default_timeout_seconds()
        self.max_retries = max_retries
        self._transport = transport

    # ------------------------------------------------------------ search

    async def search(
        self, query: str, *, top_k: int = 10
    ) -> tuple[list[SearchResult], list[str]]:
        """Return Indian Kanoon search hits for a query."""

        if not self.enabled:
            return [], ["Indian Kanoon connector is disabled."]

        warnings: list[str] = []
        if self._transport is None and resolve_kanoon_api_key():
            try:
                api_res = await search_kanoon_api(
                    query, top_k=top_k, timeout_seconds=self.timeout_seconds
                )
                now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                api_results = [
                    SearchResult(
                        title=item["title"],
                        url=item["url"],
                        snippet=item["headline"] or None,
                        source="indian_kanoon",
                        retrieval_timestamp=now,
                        publication_date=item["publishdate"],
                        raw={
                            "doc_id": item["tid"],
                            "court": item["court"],
                            "publication_date": item["publishdate"],
                            "numcites": item["numcites"],
                            "numcitedby": item["numcitedby"],
                        },
                    )
                    for item in api_res["docs"]
                ]
                return api_results, warnings
            except Exception as exc:  # noqa: BLE001 - fall back to HTML
                warnings.append(f"Indian Kanoon API unavailable ({type(exc).__name__}); falling back to web search.")

        results: list[SearchResult] = []

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self._transport
            ) as client:
                response = await client.get(
                    _INDIAN_KANOON_SEARCH,
                    params={"formInput": query},
                    headers=STANDARD_BROWSER_HEADERS,
                )

                if response.status_code == 429:
                    warnings.append("Indian Kanoon rate limit was reached.")
                    return [], warnings

                if response.status_code >= 500:
                    warnings.append(f"Indian Kanoon returned HTTP {response.status_code}.")
                    return [], warnings

                response.raise_for_status()

        except httpx.TimeoutException:
            warnings.append("Indian Kanoon search timed out.")
            return [], warnings
        except httpx.HTTPError as exc:  # noqa: BLE001
            warnings.append(f"Indian Kanoon search could not be reached: {exc}")
            return [], warnings

        try:
            results = self.parse_search_html(response.text, top_k=top_k)
        except Exception:  # noqa: BLE001
            warnings.append("Indian Kanoon returned unparsable HTML.")
            return [], warnings

        return results, warnings

    def parse_search_html(
        self, html: str, *, top_k: int = 10
    ) -> list[SearchResult]:
        """Parse Indian Kanoon HTML response and extract structured results."""
        results: list[SearchResult] = []
        soup = BeautifulSoup(html, "html.parser")

        # Look for structured result containers first
        result_divs = soup.find_all("div", class_="result")
        if not result_divs:
            result_divs = soup.find_all("div", class_="result_title")

        if result_divs:
            for item_div in result_divs:
                link = item_div.find("a", href=True) if item_div.name != "a" else item_div
                if not link:
                    continue
                href = link.get("href", "")
                doc_match = re.match(r"^/doc/(\d+)/?$", href)
                if not doc_match:
                    continue
                doc_id = doc_match.group(1)
                full_url = f"https://indiankanoon.org/doc/{doc_id}/"
                title = link.get_text(" ", strip=True) or f"Judgment {doc_id}"

                headline_div = item_div.find("div", class_="headline")
                snippet = headline_div.get_text(" ", strip=True) if headline_div else None
                docsource_div = item_div.find("div", class_="docsource")
                court = docsource_div.get_text(" ", strip=True) if docsource_div else None
                date_div = item_div.find("div", class_="date")
                publication_date = (
                    date_div.get_text(" ", strip=True) if date_div else None
                )

                raw: dict[str, Any] = {"doc_id": doc_id}
                if court:
                    raw["court"] = court
                if publication_date:
                    raw["publication_date"] = publication_date

                results.append(
                    SearchResult(
                        title=title,
                        url=full_url,
                        snippet=snippet,
                        source="indian_kanoon",
                        retrieval_timestamp=time.strftime(
                            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
                        ),
                        publication_date=publication_date,
                        raw=raw,
                    )
                )
                if len(results) >= top_k:
                    break
        else:
            for link in soup.find_all("a", href=True)[: top_k * 3]:
                href = link.get("href", "")
                text = link.get_text(" ", strip=True)
                if not text or not href:
                    continue

                doc_match = re.match(r"^/doc/(\d+)/?$", href)
                if not doc_match:
                    continue

                doc_id = doc_match.group(1)
                full_url = f"https://indiankanoon.org/doc/{doc_id}/"

                results.append(
                    SearchResult(
                        title=text or f"Judgment {doc_id}",
                        url=full_url,
                        snippet=None,
                        source="indian_kanoon",
                        retrieval_timestamp=time.strftime(
                            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
                        ),
                        raw={"doc_id": doc_id},
                    )
                )

                if len(results) >= top_k:
                    break

        return results

    def parse_document_html(
        self, html: str
    ) -> tuple[Optional[str], str, Optional[str]]:
        """Parse Indian Kanoon judgment HTML into title, body text, and date."""
        try:
            soup = BeautifulSoup(html, "html.parser")
        except Exception:
            return None, html[: default_max_bytes()], None

        publication_date = None
        date_el = soup.find("div", class_="date")
        if date_el is None:
            date_el = soup.find("span", class_="date")
        if date_el is not None:
            publication_date = date_el.get_text(" ", strip=True) or None
        if not publication_date:
            meta_el = soup.find("meta", attrs={"name": "citation_publication_date"})
            if meta_el is not None:
                publication_date = meta_el.get("content") or None

        for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
            tag.decompose()
        for sel in (".ad_doc", ".doc_research", ".ik_banner", ".right_sidebar", ".hidden_text", ".doc_cite_count", ".searchbox"):
            for node in soup.select(sel):
                node.decompose()

        body_el = (
            soup.find("div", class_="judgments")
            or soup.find("div", class_="doc_content")
            or soup.find("article")
            or soup
        )
        text = body_el.get_text("\n", strip=True)
        title_el = soup.find("title")
        title = title_el.get_text(strip=True) if title_el else None
        return title, text[: default_max_bytes()], publication_date

    # ------------------------------------------------------------ fetch

    async def fetch(self, url: str) -> FetchResult:
        """Fetch an Indian Kanoon judgment page and return its text content."""
        doc_match = re.search(r"/doc/(\d+)/?", url)
        if self._transport is None and doc_match and resolve_kanoon_api_key():
            try:
                doc = await fetch_kanoon_doc_api(
                    doc_match.group(1), timeout_seconds=self.timeout_seconds
                )
                return FetchResult(
                    url=doc["url"],
                    title=doc["title"],
                    content=doc["text"],
                    content_type="text/plain",
                    status_code=200,
                    retrieval_timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    publication_date=doc["publishdate"],
                )
            except Exception:  # noqa: BLE001 - fall back to safe_fetch HTML
                pass

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self._transport
            ) as client:
                response = await safe_fetch(
                    url,
                    client=client,
                    allowed_hosts={"indiankanoon.org", "www.indiankanoon.org"},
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

    # ------------------------------------------------------------ metadata

    async def metadata(self, url: str) -> dict[str, Any]:
        """Return basic metadata for an Indian Kanoon URL."""

        fetch_result = await self.fetch(url)
        if fetch_result.access_failed:
            return {
                "url": url,
                "access_failed": True,
                "reason": fetch_result.failure_reason,
            }

        # Extract doc_id from URL.
        doc_match = re.search(r"/doc/(\d+)/", url)
        doc_id = doc_match.group(1) if doc_match else None

        return {
            "url": url,
            "doc_id": doc_id,
            "title": fetch_result.title,
            "content_type": fetch_result.content_type,
            "status_code": fetch_result.status_code,
            "publication_date": fetch_result.publication_date,
            "retrieved_at": fetch_result.retrieval_timestamp,
            "source": "indian_kanoon",
        }

    # ------------------------------------------------------------ health

    async def health(self) -> ConnectorHealth:
        """Return whether Indian Kanoon is currently reachable."""

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.get(
                    "https://indiankanoon.org/",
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
