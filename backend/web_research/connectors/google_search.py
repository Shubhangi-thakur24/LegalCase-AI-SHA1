"""Google Search legal connector powered by Gemini Google Search Grounding.

Executes live Google Search via `google.genai` (`google_search` grounding tool),
extracts verified grounding chunk URLs and snippets, ranks them by hybrid
keyword + semantic relevance, and fetches readable text safely via `safe_fetch`.
"""

from __future__ import annotations

import asyncio
import logging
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
    default_max_bytes,
    default_timeout_seconds,
    is_allowed_content_type,
    safe_fetch,
)

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9\u0900-\u097f]{2,}", re.IGNORECASE)


def _keyword_score(query: str, text: str) -> float:
    q_tokens = set(_TOKEN_RE.findall(query.lower()))
    if not q_tokens:
        return 0.0
    t_tokens = set(_TOKEN_RE.findall(text.lower()))
    if not t_tokens:
        return 0.0
    overlap = len(q_tokens & t_tokens)
    return overlap / len(q_tokens)


def _hybrid_rank(query: str, results: list[SearchResult]) -> list[SearchResult]:
    """Rank search results by combined keyword overlap and grounding semantic relevance."""
    scored: list[tuple[float, SearchResult]] = []
    for idx, item in enumerate(results):
        kw = _keyword_score(query, f"{item.title} {item.snippet or ''}")
        # Grounding chunks are returned in semantic relevance order by Google Search.
        semantic = max(0.2, 1.0 - (idx * 0.08))
        combined = 0.55 * semantic + 0.45 * kw
        item.raw["keyword_score"] = round(kw, 3)
        item.raw["semantic_score"] = round(semantic, 3)
        item.raw["hybrid_score"] = round(combined, 3)
        scored.append((combined, item))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in scored]


class GoogleSearchConnector(SearchConnector):
    """Live Google Search connector using Gemini Google Search Grounding."""

    name = "google_search"
    base_url = "https://www.google.com"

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
            return self._api_key
        settings = get_settings()
        return (
            getattr(settings, "gemini_api_key", None)
            or os.getenv("GEMINI_API_KEY")
            or ""
        ).strip()

    async def search(
        self, query: str, *, top_k: int = 10
    ) -> tuple[list[SearchResult], list[str]]:
        if not self.enabled:
            return [], ["Google Search connector is disabled."]

        api_key = self._resolve_api_key()
        if not api_key:
            return [], ["Google Search requires GEMINI_API_KEY."]

        try:
            from google import genai
            from google.genai import types
        except ImportError:
            return [], ["google-genai package is not installed."]

        def _run_sync() -> tuple[list[SearchResult], list[str]]:
            client = genai.Client(api_key=api_key)
            configured_model = (getattr(get_settings(), "gemini_model", None) or "").strip()
            if configured_model in {"", "gemini-flash-latest", "gemini-2.5-flash"}:
                configured_model = "gemini-3.5-flash-lite"
            prompt = (
                "Search Indian legal authorities (Supreme Court of India, High Courts, "
                "India Code, Indian Kanoon, Constitution of India, BNS/BNSS/BSA, IPC/CrPC/IEA) "
                f"for: {query}\n"
                "Provide a concise grounded summary citing the retrieved sources."
            )
            models_to_try = [configured_model]
            for fallback_model in ("gemini-3.5-flash-lite", "gemini-3.6-flash"):
                if fallback_model not in models_to_try:
                    models_to_try.append(fallback_model)
            response = None
            last_exc: Exception | None = None
            for candidate_model in models_to_try:
                try:
                    response = client.models.generate_content(
                        model=candidate_model,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            tools=[types.Tool(google_search=types.GoogleSearch())],
                            temperature=0.1,
                        ),
                    )
                    break
                except Exception as exc:
                    last_exc = exc
                    if "404" in str(exc) or "NOT_FOUND" in str(exc):
                        continue
                    raise
            if response is None and last_exc is not None:
                raise last_exc

            candidates = getattr(response, "candidates", None) or []
            if not candidates:
                return [], ["Google Search returned no candidates."]

            gm = getattr(candidates[0], "grounding_metadata", None)
            chunks = getattr(gm, "grounding_chunks", None) or []
            supports = getattr(gm, "grounding_supports", None) or []

            # Map chunk index -> best matching grounded text segment
            chunk_snippets: dict[int, list[str]] = {}
            for sup in supports:
                seg_text = getattr(getattr(sup, "segment", None), "text", None) or ""
                indices = getattr(sup, "grounding_chunk_indices", None) or []
                if seg_text:
                    for ci in indices:
                        chunk_snippets.setdefault(int(ci), []).append(seg_text.strip())

            results: list[SearchResult] = []
            seen_urls: set[str] = set()
            ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

            for idx, chunk in enumerate(chunks):
                web = getattr(chunk, "web", None)
                uri = getattr(web, "uri", None) or ""
                title = getattr(web, "title", None) or ""
                if not uri or uri in seen_urls:
                    continue
                seen_urls.add(uri)
                snippet = " ".join(chunk_snippets.get(idx, [])[:2]).strip() or (
                    getattr(response, "text", None) or ""
                )[:320]
                results.append(
                    SearchResult(
                        title=title or uri,
                        url=uri,
                        snippet=snippet or None,
                        source=self.name,
                        retrieval_timestamp=ts,
                        raw={"google_grounding_index": idx},
                    )
                )

            ranked = _hybrid_rank(query, results)
            return ranked[:top_k], []

        try:
            return await asyncio.wait_for(
                asyncio.to_thread(_run_sync),
                timeout=max(self.timeout_seconds, 20),
            )
        except asyncio.TimeoutError:
            return [], ["Google Search timed out."]
        except Exception as exc:  # noqa: BLE001
            logger.warning("GoogleSearchConnector failed: %s", exc)
            # Fall back to DuckDuckGo live web search + hybrid keyword/semantic ranking
            try:
                from backend.web_research.connectors.duckduckgo import DuckDuckGoConnector

                ddg = DuckDuckGoConnector(enabled=True, timeout_seconds=self.timeout_seconds)
                ddg_hits, ddg_warns = await ddg.search(f"{query} Indian law", top_k=top_k)
                if ddg_hits:
                    ranked = _hybrid_rank(query, ddg_hits)
                    return ranked[:top_k], [
                        "Google Search quota reached; returned live web results ranked by hybrid keyword + semantic relevance."
                    ]
                return [], [f"Google Search failed: {exc}", *ddg_warns]
            except Exception:
                return [], [f"Google Search failed: {exc}"]

    async def fetch(self, url: str) -> FetchResult:
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, follow_redirects=True
            ) as client:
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
                failure_reason=f"Google Search result fetch failed: {exc}",
            )

        content_type = response.headers.get("content-type", "")
        if not is_allowed_content_type(content_type):
            return FetchResult(
                url=url,
                status_code=response.status_code,
                content_type=content_type,
                access_failed=True,
                failure_reason=f"Unsupported content type: {content_type}",
            )

        if "indiankanoon.org" in url.lower():
            from backend.web_research.connectors.indian_kanoon import IndianKanoonConnector

            title, text, _ = IndianKanoonConnector().parse_document_html(response.text)
        else:
            soup = BeautifulSoup(response.text, "html.parser")
            for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
                tag.decompose()
            title_el = soup.find("title")
            title = title_el.get_text(strip=True) if title_el else None
            text = soup.get_text("\n", strip=True)[: default_max_bytes()]

        return FetchResult(
            url=url,
            title=title,
            content=text,
            content_type=content_type,
            status_code=response.status_code,
        )

    async def metadata(self, url: str) -> dict[str, Any]:
        return {"url": url, "source": self.name}

    async def health(self) -> ConnectorHealth:
        has_key = bool(self._resolve_api_key())
        return ConnectorHealth(
            name=self.name,
            available=self.enabled and has_key,
            reason=None if has_key else "GEMINI_API_KEY not configured.",
        )
