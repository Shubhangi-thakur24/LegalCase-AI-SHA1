"""Tavily Search & Extract connector for real-time legal web research."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import time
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
_TAVILY_COOLDOWN_SECONDS = 300.0
# Shared across connector instances: callers construct a new connector per request,
# so instance-level state would never throttle repeated quota/403 failures.
_cooldown_state: dict[str, Any] = {"until": 0.0, "reason": None}
_search_inflight: dict[tuple, asyncio.Task] = {}
_extract_inflight: dict[tuple, asyncio.Task] = {}


def _is_access_or_quota_error(exc: BaseException) -> bool:
    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    return any(
        token in name or token in msg
        for token in (
            "forbiddenerror",
            "invalidapikey",
            "usagelimit",
            "usage limit",
            "unauthorized",
            "403",
            "401",
            "exceeds your plan",
        )
    )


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
        raw = (
            self._api_key
            or getattr(get_settings(), "tavily_api_key", None)
            or os.getenv("TAVILY_API_KEY")
            or ""
        ).strip()
        if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in {"'", '"'}:
            raw = raw[1:-1].strip()
        return raw

    def _in_cooldown(self) -> bool:
        if _cooldown_state["until"] <= time.monotonic():
            _cooldown_state["until"] = 0.0
            _cooldown_state["reason"] = None
            return False
        return True

    def _trip_cooldown(self, exc: BaseException) -> str:
        reason = (
            "Tavily access forbidden or plan quota exceeded (verify TAVILY_API_KEY and quota)."
            if _is_access_or_quota_error(exc)
            else f"Tavily search error: {type(exc).__name__}"
        )
        if _is_access_or_quota_error(exc):
            _cooldown_state["until"] = time.monotonic() + _TAVILY_COOLDOWN_SECONDS
            _cooldown_state["reason"] = reason
        return reason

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
        if str(getattr(get_settings(), "web_search_provider", "duckduckgo")).strip().lower() != "tavily":
            return [], ["Tavily is not the configured web search provider."]
        api_key = self._resolve_api_key()
        if not api_key:
            return [], ["TAVILY_API_KEY is not configured."]
        if self._in_cooldown():
            return [], [_cooldown_state["reason"] or "Tavily temporarily unavailable."]

        max_res = max(1, min(top_k, 10))
        domains = tuple(sorted(d.lower() for d in (include_domains or ())))
        cache_key = (
            hashlib.sha256(api_key.encode()).hexdigest()[:16],
            " ".join(query.split()).casefold()[:400],
            max_res,
            domains,
            prioritize_official,
        )
        inflight_key = (id(asyncio.get_running_loop()), cache_key)
        task = _search_inflight.get(inflight_key)
        if task is None:
            task = asyncio.create_task(
                self._search_uncached(
                    query,
                    top_k=max_res,
                    include_domains=include_domains,
                    prioritize_official=prioritize_official,
                )
            )
            _search_inflight[inflight_key] = task
        try:
            result = await asyncio.shield(task)
            return list(result[0]), list(result[1])
        finally:
            if task.done() and _search_inflight.get(inflight_key) is task:
                _search_inflight.pop(inflight_key, None)

    async def _search_uncached(
        self,
        query: str,
        *,
        top_k: int,
        include_domains: Optional[list[str]],
        prioritize_official: bool,
    ) -> tuple[list[SearchResult], list[str]]:
        api_key = self._resolve_api_key()

        try:
            from tavily import AsyncTavilyClient

            client = AsyncTavilyClient(api_key=api_key)
            clean_query = query.strip()[:400]
            max_res = max(1, min(top_k, 10))
            params: dict[str, Any] = {
                "query": clean_query,
                "max_results": max_res,
                "search_depth": "advanced",
                "max_age_hours": 0,
                "include_images": prioritize_official,
            }
            if include_domains:
                params["include_domains"] = include_domains
            elif prioritize_official:
                params.update(
                    include_domains=_OFFICIAL_INDIAN_DOMAINS,
                    include_domains_mode="prefer",
                )
            response = await client.search(**params)

            now = self.now_iso()
            results: list[SearchResult] = []
            seen_urls: set[str] = set()
            warnings: list[str] = []
            for item in response.get("results") or []:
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
                        raw={"score": item.get("score"), "request_id": response.get("request_id")},
                    )
                )
            return results[: max_res * 2], warnings
        except Exception as exc:
            logger.warning("Tavily search failed (%s)", type(exc).__name__)
            return [], [self._trip_cooldown(exc)]

    async def fetch(self, url: str) -> FetchResult:
        now = self.now_iso()
        if not self.enabled:
            return FetchResult(url=url, access_failed=True, failure_reason="Connector disabled.", retrieval_timestamp=now)
        api_key = self._resolve_api_key()
        if not api_key:
            return FetchResult(url=url, access_failed=True, failure_reason="TAVILY_API_KEY is not configured.", retrieval_timestamp=now)

        cache_key = (hashlib.sha256(api_key.encode()).hexdigest()[:16], url.strip())
        inflight_key = (id(asyncio.get_running_loop()), cache_key)
        task = _extract_inflight.get(inflight_key)
        if task is None:
            task = asyncio.create_task(self._fetch_uncached(url, now))
            _extract_inflight[inflight_key] = task
        try:
            result = await asyncio.shield(task)
            return result
        finally:
            if task.done() and _extract_inflight.get(inflight_key) is task:
                _extract_inflight.pop(inflight_key, None)

    async def _fetch_uncached(self, url: str, now: str) -> FetchResult:
        api_key = self._resolve_api_key()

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
        in_cooldown = self._in_cooldown()
        available = bool(self.enabled and api_key and not in_cooldown)
        failure_reason = (
            _cooldown_state["reason"]
            if in_cooldown
            else (None if available else "TAVILY_API_KEY is not configured or connector is disabled.")
        )
        return ConnectorHealth(
            name=self.name,
            available=available,
            last_checked=self.now_iso(),
            failure_reason=failure_reason,
        )
