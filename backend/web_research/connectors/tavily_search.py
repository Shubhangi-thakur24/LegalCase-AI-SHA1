"""Tavily Search & Extract connector for real-time legal web research."""

from __future__ import annotations

import logging
import os
from typing import Any, Optional

from backend.core.config import get_settings
from backend.web_research.connectors.base import (
    ConnectorHealth,
    FetchResult,
    SearchConnector,
    SearchResult,
)
from backend.web_research.security import default_timeout_seconds

logger = logging.getLogger(__name__)


_OFFICIAL_INDIAN_DOMAINS = [
    "sci.gov.in",
    "judgments.ecourts.gov.in",
    "ecourts.gov.in",
    "indiacode.nic.in",
    "indiacode.gov.in",
    "egazette.gov.in",
    "legislative.gov.in",
    "cdnbbsr.s3waas.gov.in",
    "cdn.s3waas.gov.in",
    "delhihighcourt.nic.in",
    "bombayhighcourt.nic.in",
    "calcuttahighcourt.gov.in",
    "hcmadras.tn.gov.in",
    "allahabadhighcourt.in",
    "highcourtofkerala.nic.in",
    "indiankanoon.org",
]


class TavilySearchConnector(SearchConnector):
    """Live web search and URL extraction connector powered by Tavily Python SDK."""

    name = "tavily"
    base_url = "https://api.tavily.com"

    def __init__(
        self,
        *,
        enabled: bool = True,
        timeout_seconds: Optional[int] = None,
        api_key: Optional[str] = None,
    ) -> None:
        self.enabled = enabled
        self.timeout_seconds = timeout_seconds or default_timeout_seconds()
        self._api_key = api_key

    def _resolve_api_key(self) -> str:
        if self._api_key:
            return self._api_key.strip()
        settings = get_settings()
        return (
            getattr(settings, "tavily_api_key", None)
            or os.getenv("TAVILY_API_KEY")
            or ""
        ).strip()

    async def search(
        self,
        query: str,
        *,
        top_k: int = 10,
        include_domains: Optional[list[str]] = None,
        prioritize_official: bool = True,
    ) -> tuple[list[SearchResult], list[str]]:
        if not self.enabled:
            return [], ["Tavily connector is disabled."]
        api_key = self._resolve_api_key()
        if not api_key:
            return [], ["TAVILY_API_KEY is not configured."]

        try:
            import asyncio
            from tavily import AsyncTavilyClient

            client = AsyncTavilyClient(api_key=api_key)
            clean_query = query.strip()[:400]
            max_res = max(1, min(top_k, 10))
            if include_domains:
                responses = [
                    await client.search(
                        query=clean_query,
                        max_results=max_res,
                        search_depth="advanced",
                        include_domains=include_domains,
                    )
                ]
            elif prioritize_official:
                responses = await asyncio.gather(
                    client.search(
                        query=clean_query,
                        max_results=max_res,
                        search_depth="advanced",
                        include_images=True,
                        include_domains=_OFFICIAL_INDIAN_DOMAINS,
                    ),
                    client.search(
                        query=clean_query,
                        max_results=max(3, min(max_res, 5)),
                        search_depth="advanced",
                        include_images=True,
                    ),
                    return_exceptions=True,
                )
            else:
                responses = [
                    await client.search(
                        query=clean_query,
                        max_results=max_res,
                        search_depth="advanced",
                    )
                ]

            now = self.now_iso()
            results: list[SearchResult] = []
            seen_urls: set[str] = set()
            warnings: list[str] = []
            for resp in responses:
                if isinstance(resp, Exception):
                    warnings.append(f"Tavily search error: {type(resp).__name__}")
                    continue
                for item in resp.get("results") or []:
                    url = str(item.get("url") or "").strip()
                    if not url or url in seen_urls:
                        continue
                    seen_urls.add(url)
                    results.append(
                        SearchResult(
                            title=str(item.get("title") or url),
                            url=url,
                            snippet=str(item.get("content") or "")[:1200] or None,
                            source=self.name,
                            retrieval_timestamp=now,
                            publication_date=item.get("published_date"),
                            raw={"score": item.get("score"), "request_id": resp.get("request_id"), "images": item.get("images") or []},
                        )
                    )
            return results[: max_res * 2], warnings if not results else []
        except Exception as exc:
            logger.warning("Tavily search failed: %s", exc)
            return [], [f"Tavily search error: {type(exc).__name__}"]

    async def fetch(self, url: str) -> FetchResult:
        now = self.now_iso()
        if not self.enabled:
            return FetchResult(url=url, access_failed=True, failure_reason="Connector disabled.", retrieval_timestamp=now)
        api_key = self._resolve_api_key()
        if not api_key:
            return FetchResult(url=url, access_failed=True, failure_reason="TAVILY_API_KEY is not configured.", retrieval_timestamp=now)

        try:
            from tavily import AsyncTavilyClient

            client = AsyncTavilyClient(api_key=api_key)
            resp = await client.extract(urls=[url], extract_depth="advanced")
            items = resp.get("results") or []
            if not items:
                return FetchResult(url=url, access_failed=True, failure_reason="No extractable content returned.", retrieval_timestamp=now)
            first = items[0]
            content = str(first.get("raw_content") or first.get("content") or "").strip()
            return FetchResult(
                url=str(first.get("url") or url),
                title=first.get("title"),
                content=content or None,
                content_type="text/plain",
                status_code=200 if content else None,
                retrieval_timestamp=now,
                access_failed=not bool(content),
                failure_reason=None if content else "Empty extracted content.",
                raw=first,
            )
        except Exception as exc:
            logger.warning("Tavily extract failed for %s: %s", url, exc)
            return FetchResult(
                url=url,
                access_failed=True,
                failure_reason=f"Tavily extract error: {type(exc).__name__}",
                retrieval_timestamp=now,
            )

    async def metadata(self, url: str) -> dict[str, Any]:
        return {"url": url, "source": self.name, "retrieval_timestamp": self.now_iso()}

    async def health(self) -> ConnectorHealth:
        api_key = self._resolve_api_key()
        available = bool(self.enabled and api_key)
        return ConnectorHealth(
            name=self.name,
            available=available,
            last_checked=self.now_iso(),
            failure_reason=None if available else "TAVILY_API_KEY is not configured or connector is disabled.",
        )
