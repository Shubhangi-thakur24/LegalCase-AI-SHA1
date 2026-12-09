from __future__ import annotations

import asyncio
import hashlib
import logging
import hmac
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.dependencies import require_super_admin
from backend.core.config import get_settings
from backend.core.rate_limit import limiter
from backend.database.models import LegalNewsArticle, LegalNewsRefresh, User
from backend.database.session import SessionLocal, get_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/legal-news", tags=["Legal News"])
QUERIES = {
    "Supreme Court": "latest Supreme Court of India judgments and announcements",
    "High Courts": "recent Indian High Court judgments and judiciary updates",
    "Legislation & policy": "latest Indian legislation legal reforms parliament regulatory developments",
}
OFFICIAL = (".gov.in", ".nic.in", "sci.gov.in", "ecourts.gov.in")
REFRESH_INTERVAL = timedelta(minutes=5)
ACTIVE_REFRESH_TTL = timedelta(minutes=10)
RETRY_COOLDOWN = timedelta(seconds=30)
POSTGRES_ENCODINGS = {"UTF8": "utf-8", "WIN1252": "cp1252", "LATIN1": "latin1", "SQL_ASCII": "ascii"}


def _database_text(value: str | None, encoding: str) -> str | None:
    if value is None:
        return None
    if "\x00" in value:
        return None
    try:
        value.encode(encoding)
        return value
    except UnicodeEncodeError:
        return None


def _needs_refresh(articles: list, state: LegalNewsRefresh | None, now: datetime, retry: bool = False) -> bool:
    if state and state.status == "refreshing" and state.last_started_at and now - state.last_started_at < ACTIVE_REFRESH_TTL:
        return False
    if not retry and not articles and state and state.last_error_at and now - state.last_error_at < RETRY_COOLDOWN:
        return False
    return not articles or not state or not state.last_success_at or now - state.last_success_at >= REFRESH_INTERVAL


async def refresh_if_needed() -> None:
    async with SessionLocal() as db:
        articles_exist = bool((await db.scalars(select(LegalNewsArticle.id).limit(1))).first())
        state = await db.get(LegalNewsRefresh, 1)
    if _needs_refresh([True] if articles_exist else [], state, datetime.now(timezone.utc)):
        await refresh_with_lock()


def _canonical_image_url(raw: str | None) -> str | None:
    if not raw:
        return None
    url = _canonical_url(raw)
    return url if url and url.startswith("https://") else None


def _canonical_url(raw: str) -> str | None:
    try:
        parts = urlsplit(raw.strip())
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password:
            return None
        _ = parts.port  # Validate malformed ports before persisting external links.
        query = [(k, v) for k, v in parse_qsl(parts.query) if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"}]
        host = parts.hostname.encode("idna").decode("ascii").lower()
        if ":" in host: host = f"[{host}]"
        netloc = f"{host}:{parts.port}" if parts.port else host
        path = quote(parts.path.rstrip("/"), safe="/%:@!$&'()*+,;=-._~")
        return urlunsplit((parts.scheme.lower(), netloc, path, urlencode(query), ""))
    except ValueError:
        return None


async def refresh_news() -> bool:
    now = datetime.now(timezone.utc)
    async with SessionLocal() as db:
        state = await db.get(LegalNewsRefresh, 1) or LegalNewsRefresh(id=1, status="refreshing")
        state.status, state.last_started_at, state.last_error = "refreshing", now, None
        db.add(state)
        await db.commit()
    try:
        from backend.web_research.connectors.tavily_search import TavilySearchConnector
        connector = TavilySearchConnector(enabled=True)
        results = await asyncio.gather(
            *(asyncio.wait_for(connector.search(query, top_k=6), timeout=25) for query in QUERIES.values()),
            return_exceptions=True,
        )
        hits = []
        for category, result in zip(QUERIES, results):
            if isinstance(result, Exception):
                logger.warning("Legal news Tavily query failed (%s).", category)
                continue
            found, warnings = result
            hits.extend((hit, category) for hit in found)
            if warnings and not found:
                logger.warning("Legal news Tavily query returned no results (%s).", category)
        if not hits:
            from backend.web_research.connectors.duckduckgo import DuckDuckGoConnector
            from backend.web_research.connectors.google_search import GoogleSearchConnector

            for fallback in (GoogleSearchConnector(enabled=True), DuckDuckGoConnector(enabled=True)):
                fb_results = await asyncio.gather(
                    *(asyncio.wait_for(fallback.search(query, top_k=6), timeout=20) for query in QUERIES.values()),
                    return_exceptions=True,
                )
                for category, result in zip(QUERIES, fb_results):
                    if isinstance(result, Exception):
                        continue
                    found, _ = result
                    hits.extend((hit, category) for hit in found)
                if hits:
                    break
        if not hits:
            raise RuntimeError("No live legal news results available from search providers")
        async with SessionLocal() as db:
            server_encoding = (await db.scalar(text("SHOW server_encoding")) or "UTF8").upper()
            text_encoding = POSTGRES_ENCODINGS.get(server_encoding, "utf-8")
            added, seen, fresh_cutoff = 0, set(), now - timedelta(days=30)
            known_hashes = set((await db.scalars(select(LegalNewsArticle.content_hash).where(LegalNewsArticle.retrieved_at >= fresh_cutoff))).all())
            existing_urls = set((await db.scalars(select(LegalNewsArticle.original_url).where(LegalNewsArticle.retrieved_at >= fresh_cutoff))).all())
            used_image_urls = set((await db.scalars(select(LegalNewsArticle.image_url).where(LegalNewsArticle.retrieved_at >= fresh_cutoff, LegalNewsArticle.image_url.is_not(None)))).all())
            for hit, category in hits:
                url = _canonical_url(hit.url)
                if not url or url in seen:
                    continue
                seen.add(url)
                published = None
                try:
                    value = getattr(hit, "publication_date", None)
                    if value:
                        published = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
                        if published.tzinfo is None: published = published.replace(tzinfo=timezone.utc)
                except ValueError:
                    pass
                if published and published < fresh_cutoff:
                    continue
                if url in existing_urls:
                    continue
                title = _database_text((str(hit.title or "").strip() or url)[:500], text_encoding)
                if not title:
                    logger.info("Legal news result skipped because its headline is unsupported by database encoding.")
                    continue
                publisher = (urlsplit(url).hostname or "Unknown publisher").removeprefix("www.")[:255]
                content_hash = hashlib.sha256((title.lower() + "|" + publisher).encode()).hexdigest()
                if content_hash in known_hashes:
                    continue
                known_hashes.add(content_hash)
                existing_urls.add(url)
                description = _database_text((str(hit.snippet or "").strip() or None), text_encoding)
                # Search descriptions are source-provided; Gemini must not hold up the feed.
                if len(url) > 1500:
                    continue
                image_url = next((
                    candidate
                    for image in (getattr(hit, "raw", {}).get("images") or [])
                    if isinstance(image, dict)
                    and (candidate := _canonical_image_url(image.get("url")))
                    and candidate not in used_image_urls
                ), None)
                if image_url:
                    used_image_urls.add(image_url)
                db.add(LegalNewsArticle(headline=title, original_url=url, image_url=image_url, publisher=publisher, published_at=published, retrieved_at=now, category=category, original_description=description[:1200] if description else None, ai_summary=None, why_it_matters=None, source_type="official" if any(publisher.endswith(domain) for domain in OFFICIAL) else "publisher", content_hash=content_hash))
                added += 1
            state = await db.get(LegalNewsRefresh, 1)
            if state:
                state.status, state.last_success_at = "healthy", now
                state.articles_retrieved, state.articles_added = len(hits), added
                state.last_error = None
            await db.commit()
            await db.execute(text("DELETE FROM legal_news_articles WHERE retrieved_at < :cutoff"), {"cutoff": fresh_cutoff})
            await db.commit()
        return True
    except Exception as exc:
        original = getattr(exc, "orig", None)
        logger.warning("Legal news refresh failed (%s; database_code=%s; constraint=%s).", type(exc).__name__, getattr(original, "sqlstate", None), getattr(original, "constraint_name", None))
        async with SessionLocal() as db:
            state = await db.get(LegalNewsRefresh, 1)
            if state:
                state.status, state.last_error_at = "unavailable", datetime.now(timezone.utc)
                state.last_error = type(exc).__name__
                await db.commit()
        return False


async def refresh_with_lock() -> bool:
    from backend.database.session import engine
    async with engine.connect() as conn:
        locked = await conn.scalar(text("SELECT pg_try_advisory_lock(781233040)"))
        if not locked:
            return False
        try:
            return await refresh_news()
        finally:
            await conn.execute(text("SELECT pg_advisory_unlock(781233040)"))


async def scheduled_refresh() -> None:
    """One PostgreSQL advisory lock winner refreshes per environment every five minutes."""
    while True:
        started = asyncio.get_running_loop().time()
        try:
            await refresh_with_lock()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.info("Scheduled legal news refresh skipped (%s).", type(exc).__name__)
        interval = max(30, get_settings().legal_news_refresh_interval_seconds)
        await asyncio.sleep(max(0, interval - (asyncio.get_running_loop().time() - started)))


@router.get("")
async def latest_news(background_tasks: BackgroundTasks, limit: int = 12, retry: bool = False, db: AsyncSession = Depends(get_db)):
    limit = max(1, min(limit, 30))
    articles = (await db.scalars(select(LegalNewsArticle).order_by(LegalNewsArticle.published_at.desc().nullslast(), LegalNewsArticle.retrieved_at.desc()).limit(limit))).all()
    state = await db.get(LegalNewsRefresh, 1)
    should_refresh = _needs_refresh(articles, state, datetime.now(timezone.utc), retry)
    if should_refresh and background_tasks is not None:
        background_tasks.add_task(refresh_if_needed)
    return {"items": [{"id": str(item.id), "headline": item.headline, "url": item.original_url, "imageUrl": item.image_url, "publisher": item.publisher, "publishedAt": item.published_at.isoformat() if item.published_at else None, "retrievedAt": item.retrieved_at.isoformat(), "category": item.category, "description": item.original_description, "summary": item.ai_summary, "whyItMatters": item.why_it_matters, "summaryIsAi": bool(item.ai_summary), "sourceType": item.source_type} for item in articles], "status": "refreshing" if should_refresh else (state.status if state else "pending"), "lastUpdated": state.last_success_at.isoformat() if state and state.last_success_at else None, "lastErrorAt": state.last_error_at.isoformat() if state and state.last_error_at else None}


@router.post("/refresh")
@limiter.limit("1/5minutes")
async def manual_refresh(request: Request, _: User = Depends(require_super_admin)):
    return {"status": "complete" if await refresh_with_lock() else "unavailable_or_running"}


@router.post("/scheduled-refresh")
@limiter.limit("1/minute")
async def external_scheduled_refresh(request: Request):
    expected = get_settings().legal_news_scheduler_token
    supplied = request.headers.get("X-Scheduler-Token", "")
    if not expected or not hmac.compare_digest(expected, supplied):
        raise HTTPException(status_code=401, detail="Unauthorized scheduler request")
    return {"status": "complete" if await refresh_with_lock() else "already_running"}
