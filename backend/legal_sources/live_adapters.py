from __future__ import annotations

import asyncio
import hashlib
import html
import ipaddress
import json
import os
import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Protocol, Sequence

ALLOWED_LEGAL_DOMAINS: tuple[str, ...] = (
    "api.indiankanoon.org",
    "indiankanoon.org",
    "sci.gov.in",
    "indiacode.nic.in",
    "livelaw.in",
    "barandbench.com",
    "lawcommissionofindia.nic.in",
)

MAX_RESPONSE_BYTES = 1_000_000  # 1 MB cap per upstream response
DEFAULT_TIMEOUT_SECONDS = 12.0


@dataclass(frozen=True)
class RawLegalSource:
    source_id: str
    title: str
    url: str
    domain: str
    citation: str
    court: str
    decision_date: str
    raw_excerpt: str
    fetched_at: str
    source_type: str  # precedent | statute | commentary
    angle: str = ""
    metadata: dict[str, str] = field(default_factory=dict)


def validate_legal_url(url: str) -> tuple[bool, str]:
    """Allow only HTTPS URLs targeting allowlisted public Indian legal domains."""
    try:
        parsed = urllib.parse.urlparse(url.strip())
    except ValueError:
        return False, "INVALID_URL"

    if parsed.scheme != "https":
        return False, "NON_HTTPS_URL"

    host = (parsed.hostname or "").lower().rstrip(".")
    if not host or host in {"localhost", "127.0.0.1", "::1"}:
        return False, "DISALLOWED_HOST"

    try:
        ipaddress.ip_address(host)
        return False, "IP_LITERAL_BLOCKED"
    except ValueError:
        pass

    allowed = any(
        host == domain or host.endswith(f".{domain}")
        for domain in ALLOWED_LEGAL_DOMAINS
    )
    if not allowed:
        return False, "UNTRUSTED_DOMAIN"
    return True, host


class DomainRateLimiter:
    """Per-domain minimum interval throttle to respect public legal portals."""

    def __init__(self, min_interval_sec: float = 1.0) -> None:
        self._min_interval = max(0.0, min_interval_sec)
        self._locks: dict[str, asyncio.Lock] = {}
        self._last_hit: dict[str, float] = {}

    async def wait(self, domain: str) -> None:
        lock = self._locks.setdefault(domain, asyncio.Lock())
        async with lock:
            now = time.monotonic()
            elapsed = now - self._last_hit.get(domain, 0.0)
            if elapsed < self._min_interval:
                await asyncio.sleep(self._min_interval - elapsed)
            self._last_hit[domain] = time.monotonic()


class BaseLegalSourceAdapter(Protocol):
    domain: str

    async def search(
        self, query: str, angle: str, limit: int = 5
    ) -> list[RawLegalSource]:
        ...


def _strip_tags(raw_html: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", raw_html)
    return re.sub(r"\s+", " ", html.unescape(cleaned)).strip()


def _http_fetch_sync(
    url: str,
    headers: dict[str, str] | None = None,
    method: str = "GET",
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> str:
    ok, reason = validate_legal_url(url)
    if not ok:
        raise ValueError(f"Blocked URL ({reason}): {url}")

    req_headers = {"User-Agent": "EMALIS-RAG-LegalResearch/1.0"}
    if headers:
        req_headers.update(headers)

    req = urllib.request.Request(url, headers=req_headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(MAX_RESPONSE_BYTES + 1)
        if len(data) > MAX_RESPONSE_BYTES:
            data = data[:MAX_RESPONSE_BYTES]
        return data.decode("utf-8", errors="replace")


class IndianKanoonAdapter:
    """Live Indian Kanoon adapter (API token preferred; never fabricates data)."""

    domain = "indiankanoon.org"

    def __init__(
        self,
        limiter: DomainRateLimiter | None = None,
        api_token: str | None = None,
    ) -> None:
        self._limiter = limiter or DomainRateLimiter(min_interval_sec=1.0)
        self._api_token = api_token or os.getenv("INDIAN_KANOON_API_TOKEN", "").strip()

    async def search(
        self, query: str, angle: str, limit: int = 5
    ) -> list[RawLegalSource]:
        if not query.strip():
            return []

        encoded = urllib.parse.quote_plus(query.strip())
        now_iso = datetime.now(timezone.utc).isoformat()

        if self._api_token:
            await self._limiter.wait("api.indiankanoon.org")
            url = f"https://api.indiankanoon.org/search/?formInput={encoded}&pagenum=0"
            try:
                body = await asyncio.to_thread(
                    _http_fetch_sync,
                    url,
                    {"Authorization": f"Token {self._api_token}"},
                    "POST",
                )
                payload = json.loads(body)
            except Exception:
                return []

            results: list[RawLegalSource] = []
            for doc in payload.get("docs", [])[:limit]:
                tid = str(doc.get("tid", "")).strip()
                if not tid:
                    continue
                doc_url = f"https://indiankanoon.org/doc/{tid}/"
                excerpt = _strip_tags(str(doc.get("headline", "")))
                title = _strip_tags(str(doc.get("title", "")))
                if not title or not excerpt:
                    continue
                results.append(
                    RawLegalSource(
                        source_id=f"ik_{tid}",
                        title=title,
                        url=doc_url,
                        domain=self.domain,
                        citation=str(doc.get("citation", "") or f"IK:{tid}"),
                        court=str(doc.get("docsource", "Indian Court")),
                        decision_date=str(doc.get("publishdate", "")),
                        raw_excerpt=excerpt,
                        fetched_at=now_iso,
                        source_type="precedent",
                        angle=angle,
                    )
                )
            return results

        # Free public search fallback (HTML parsing only; zero synthetic fallback)
        await self._limiter.wait(self.domain)
        url = f"https://indiankanoon.org/search/?formInput={encoded}"
        try:
            page = await asyncio.to_thread(_http_fetch_sync, url)
        except Exception:
            return []

        pattern = re.compile(
            r'href="/doc/(\d+)/"[^>]*>(.*?)</a>.*?<div class="headline">(.*?)</div>',
            re.DOTALL | re.IGNORECASE,
        )
        results = []
        for match in pattern.finditer(page):
            tid, raw_title, raw_headline = match.groups()
            title = _strip_tags(raw_title)
            excerpt = _strip_tags(raw_headline)
            if not title or not excerpt:
                continue
            results.append(
                RawLegalSource(
                    source_id=f"ik_{tid}",
                    title=title,
                    url=f"https://indiankanoon.org/doc/{tid}/",
                    domain=self.domain,
                    citation=f"IK:{tid}",
                    court="Indian Court",
                    decision_date="",
                    raw_excerpt=excerpt,
                    fetched_at=now_iso,
                    source_type="precedent",
                    angle=angle,
                )
            )
            if len(results) >= limit:
                break
        return results


class IndiaCodeStatuteAdapter:
    """Live Bare Act search adapter for India Code (BNS, BNSS, BSA, Constitution)."""

    domain = "indiacode.nic.in"

    def __init__(self, limiter: DomainRateLimiter | None = None) -> None:
        self._limiter = limiter or DomainRateLimiter(min_interval_sec=1.5)

    async def search(
        self, query: str, angle: str, limit: int = 3
    ) -> list[RawLegalSource]:
        if not query.strip():
            return []
        await self._limiter.wait(self.domain)
        encoded = urllib.parse.quote_plus(query.strip())
        url = f"https://www.indiacode.nic.in/simple-search?query={encoded}"
        try:
            page = await asyncio.to_thread(_http_fetch_sync, url)
        except Exception:
            return []

        now_iso = datetime.now(timezone.utc).isoformat()
        link_pattern = re.compile(
            r'href="(/handle/[^"]+)"[^>]*>(.*?)</a>', re.DOTALL | re.IGNORECASE
        )
        results: list[RawLegalSource] = []
        for match in link_pattern.finditer(page):
            path, raw_title = match.groups()
            title = _strip_tags(raw_title)
            if len(title) < 5:
                continue
            full_url = f"https://www.indiacode.nic.in{path}"
            digest = hashlib.sha256(full_url.encode()).hexdigest()[:10]
            results.append(
                RawLegalSource(
                    source_id=f"ic_{digest}",
                    title=title,
                    url=full_url,
                    domain=self.domain,
                    citation=title,
                    court="Parliament of India / Bare Act",
                    decision_date="",
                    raw_excerpt=title,
                    fetched_at=now_iso,
                    source_type="statute",
                    angle=angle,
                )
            )
            if len(results) >= limit:
                break
        return results


class MultiSourceLegalRetriever:
    """Runs live adapters ranked by learned procedural weights with URL deduplication."""

    def __init__(self, adapters: Sequence[BaseLegalSourceAdapter]) -> None:
        self._adapters = list(adapters)

    async def search_multi_angle(
        self,
        angle_queries: dict[str, str],
        source_weights: dict[str, float] | None = None,
        limit_per_angle: int = 4,
    ) -> list[RawLegalSource]:
        weights = source_weights or {}
        ordered_adapters = sorted(
            self._adapters,
            key=lambda a: weights.get(a.domain, 1.0),
            reverse=True,
        )

        tasks = [
            adapter.search(query=q, angle=angle, limit=limit_per_angle)
            for adapter in ordered_adapters
            for angle, q in angle_queries.items()
            if q.strip()
        ]
        if not tasks:
            return []

        batches = await asyncio.gather(*tasks, return_exceptions=True)
        seen_urls: set[str] = set()
        merged: list[RawLegalSource] = []

        for batch in batches:
            if isinstance(batch, Exception):
                continue
            for item in batch:
                ok, _ = validate_legal_url(item.url)
                if not ok or item.url in seen_urls:
                    continue
                seen_urls.add(item.url)
                merged.append(item)

        merged.sort(key=lambda s: weights.get(s.domain, 1.0), reverse=True)
        return merged