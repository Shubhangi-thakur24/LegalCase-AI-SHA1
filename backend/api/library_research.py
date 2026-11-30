"""Live search across verified legal records, eCourts, and Tavily."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.database.models import User
from backend.database.session import get_db
from backend.legal_research.open_law_service import search_verified_catalog
from backend.services.ecourts_factory import get_ecourts_client
from backend.web_research.security import clean_official_reference_url

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/library/research", tags=["Library Research"])


def _web_url(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None
    parsed = urlparse(value.strip())
    return value.strip() if parsed.scheme in {"http", "https"} and parsed.hostname else None


async def _live_sources(query: str, request: Request, limit: int) -> tuple[list[dict[str, Any]], list[str]]:
    results: list[dict[str, Any]] = []
    warnings: list[str] = []

    async def search_tavily() -> None:
        try:
            from backend.web_research.connectors.tavily_search import TavilySearchConnector

            connector = TavilySearchConnector(enabled=True)
            hits, source_warnings = await connector.search(query, top_k=min(limit, 10))
            warnings.extend(source_warnings)
            extracts = await asyncio.gather(
                *(connector.fetch(hit.url) for hit in hits[:3]),
                return_exceptions=True,
            )
            extracted_by_url = {
                result.url: result.content
                for result in extracts
                if not isinstance(result, Exception) and result.content
            }
            for hit in hits:
                url = _web_url(hit.url)
                if not url:
                    continue
                title = hit.title or url
                lower = title.lower()
                category = "research" if any(word in lower for word in ("research", "paper", "journal")) else "article"
                extracted = extracted_by_url.get(url)
                excerpt = extracted or hit.snippet or ""
                results.append({
                    "doc_id": f"tavily:{url}", "title": title, "category": category,
                    "court_or_authority": "Live web search", "citation_or_number": None,
                    "source_url": url, "official_reference_url": clean_official_reference_url(url),
                    "verification_status": "UNVERIFIED_WEB", "completeness_status": "EXTRACTED_TEXT" if extracted else "SNIPPET",
                    "excerpt": excerpt[:1200], "full_text": extracted,
                    "source_kind": "web", "score": (hit.raw or {}).get("score"),
                })
        except Exception as exc:
            logger.warning("Live Tavily legal search failed: %s", type(exc).__name__)
            warnings.append("Live web search is unavailable; showing other sources where available.")

    async def search_ecourts() -> None:
        client = get_ecourts_client(request)
        if not client.config.is_available:
            warnings.append("The eCourts partner API is not enabled or configured.")
            return

        async def cases() -> None:
            try:
                page = await client.search_cases(query, page_size=min(limit, client.config.max_page_size))
                for record in page.cases:
                    raw = record.raw_source or {}
                    parties = " v. ".join(part for part in (
                        ", ".join(record.petitioners), ", ".join(record.respondents)
                    ) if part)
                    title = raw.get("caseTitle") or raw.get("title") or " — ".join(
                        part for part in (parties, record.case_type or "Court record") if part
                    )
                    cnr = record.cnr
                    url = clean_official_reference_url(
                        f"https://services.ecourts.gov.in/ecourtindia_v6/?cnr={cnr}" if cnr else None
                    )
                    results.append({
                        "doc_id": f"ecourts:case:{cnr or record.id or title}", "title": title,
                        "category": "related_cases", "court_or_authority": record.court_name or "eCourts India",
                        "citation_or_number": cnr, "source_url": url, "official_reference_url": url,
                        "verification_status": "PROVIDER_RECORD", "completeness_status": "METADATA_ONLY",
                        "excerpt": "; ".join(record.acts_and_sections[:6]) or "Live eCourts case record.",
                        "full_text": None, "source_kind": "ecourts_case", "publication_date": record.decision_date,
                    })
                warnings.extend(page.warnings)
            except Exception as exc:
                logger.warning("eCourts case search failed: %s", type(exc).__name__)
                warnings.append("Live eCourts case search failed; other sources are still available.")

        async def statutes() -> None:
            try:
                payload = await client.search_legislation_raw(query, limit=min(limit, client.config.max_page_size))
                data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
                hits = data.get("results") or data.get("provisions") or data.get("hits") or []
                if not isinstance(hits, list):
                    hits = []
                for index, item in enumerate(hits[:limit]):
                    if not isinstance(item, dict):
                        continue
                    title = str(item.get("act_name") or item.get("actName") or item.get("title") or "Legislation")
                    section = item.get("section") or item.get("provision") or item.get("number")
                    text = str(item.get("text") or item.get("full_text") or item.get("excerpt") or "")
                    url = clean_official_reference_url(item.get("official_reference_url") or item.get("url"))
                    results.append({
                        "doc_id": f"ecourts:statute:{item.get('id') or index}",
                        "title": f"{title} — {section}" if section else title,
                        "category": "statute", "court_or_authority": "eCourts / India Code",
                        "citation_or_number": str(section) if section else None,
                        "source_url": url, "official_reference_url": url,
                        "verification_status": "PROVIDER_RECORD", "completeness_status": "FULL_TEXT" if text else "METADATA_ONLY",
                        "excerpt": text[:700], "full_text": text or None, "source_kind": "ecourts_statute",
                    })
            except Exception as exc:
                logger.warning("eCourts legislation search failed: %s", type(exc).__name__)
                warnings.append("Live eCourts legislation search failed; other sources are still available.")

        await asyncio.gather(cases(), statutes())

    await asyncio.gather(search_tavily(), search_ecourts())
    source_order = {"ecourts_statute": 0, "ecourts_case": 1, "web": 2}
    results.sort(key=lambda item: source_order.get(item.get("source_kind", ""), 3))
    return results, warnings


@router.get("/query")
async def query_library_research(
    request: Request,
    q: str = Query(..., min_length=1, max_length=4000, description="Legal research query or proposition"),
    case_id: Optional[UUID] = Query(None, description="Authorized case context; private-case queries are never sent to public providers"),
    category: Optional[str] = Query(None),
    court: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=50),
    include_web: bool = Query(True, description="Include real-time Tavily and eCourts searches"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    query = q.strip()
    if not query:
        return {"query": q, "total": 0, "results": [], "warnings": ["Enter a legal search query."]}

    case = await get_authorized_case(case_id, user, db, allowed_roles={"VIEWER", "EDITOR"}) if case_id else None
    private_case = bool(case and (case.security_level or "PRIVATE").upper() == "PRIVATE")
    records, _ = await search_verified_catalog(db, query, category=category, court=court, limit=limit)
    results: list[dict[str, Any]] = [
        {
            "doc_id": item.doc_id, "title": item.title, "category": item.category,
            "court_or_authority": item.court_or_authority, "citation_or_number": item.citation_or_number,
            "source_url": clean_official_reference_url(item.source_url),
            "official_reference_url": clean_official_reference_url(item.source_url),
            "verification_status": item.verification_status, "completeness_status": item.completeness_status,
            "excerpt": (item.full_text or "")[:700], "full_text": item.full_text, "source_kind": "verified_catalog",
        }
        for item in records
    ]
    warnings: list[str] = []
    if include_web and not private_case:
        live, live_warnings = await _live_sources(query, request, limit)
        results.extend(live)
        warnings.extend(live_warnings)
    elif private_case:
        warnings.append("External search was skipped because this is a private case; its query stayed within the workspace.")

    seen: set[str] = set()
    unique = []
    for item in results:
        key = item.get("source_url") or item.get("doc_id")
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        unique.append(item)

    answer = None
    evidence = [
        {"title": item["title"], "url": item.get("official_reference_url") or item.get("source_url"), "text": item.get("excerpt") or ""}
        for item in unique if item.get("excerpt")
    ][:12]
    if evidence and not private_case:
        try:
            from backend.rag.llm.llm_factory import LLMFactory
            from backend.web_research.synthesizer import WebSynthesizer

            synthesis = await WebSynthesizer(llm=LLMFactory.create(), connector_registry=None).synthesize(
                query=query, local_passages=[], web_results=evidence, language="en"
            )
            answer = synthesis.get("answer")
            warnings.extend(synthesis.get("warnings", []))
        except Exception as exc:
            logger.info("Grounded public legal answer is unavailable: %s", type(exc).__name__)
            warnings.append("A grounded summary could not be generated; review the linked source results.")

    visible = unique[: limit * 3]
    return {"query": query, "total": len(visible), "answer": answer, "results": visible, "warnings": list(dict.fromkeys(warnings))}
