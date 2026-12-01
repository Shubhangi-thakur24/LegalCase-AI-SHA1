"""Live search across verified legal records, official courts, eCourts, and Tavily."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional
from urllib.parse import urlparse
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.database.models import User
from backend.database.session import get_db
from backend.legal_research.open_law_service import search_verified_catalog
from backend.services.document_resolution import DocumentResolutionService, make_doc_id
from backend.services.ecourts_factory import get_ecourts_client
from backend.web_research.security import classify_source_domain, clean_official_reference_url

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/library/research", tags=["Library Research"])


def _web_url(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None
    parsed = urlparse(value.strip())
    return value.strip() if parsed.scheme in {"http", "https"} and parsed.hostname else None


def _indexing_services(request: Request) -> tuple[Any, Any, Any]:
    state = getattr(request.app, "state", None)
    if state is None:
        return None, None, None
    return (
        getattr(state, "qdrant_store", None),
        getattr(state, "embedding_service", None),
        getattr(state, "keyword_search", None),
    )


async def _ensure_indexing_services(request: Request) -> tuple[Any, Any, Any]:
    qdrant_store, embedding_svc, keyword_search = _indexing_services(request)
    if qdrant_store is None and getattr(request.app.state, "qdrant_available", False):
        try:
            from backend.services.case_chat_factory import get_case_chat_service
            await get_case_chat_service(request)
            qdrant_store, embedding_svc, keyword_search = _indexing_services(request)
        except Exception:
            pass
    return qdrant_store, embedding_svc, keyword_search


async def _live_sources(
    query: str,
    request: Request,
    db: AsyncSession,
    limit: int,
) -> tuple[list[dict[str, Any]], list[str]]:
    results: list[dict[str, Any]] = []
    warnings: list[str] = []
    resolver = DocumentResolutionService()
    qdrant_store, embedding_svc, keyword_search = _indexing_services(request)

    async def search_and_resolve_web() -> None:
        try:
            from backend.web_research.connectors.supreme_court import SupremeCourtConnector
            from backend.web_research.connectors.tavily_search import TavilySearchConnector

            tavily = TavilySearchConnector(enabled=True)
            sci = SupremeCourtConnector(enabled=True)
            (tav_hits, tav_warn), (sci_hits, _) = await asyncio.gather(
                tavily.search(query, top_k=min(limit, 8), prioritize_official=True),
                sci.search(query, top_k=3),
            )
            warnings.extend(tav_warn)

            merged_hits: list[Any] = []
            seen_urls: set[str] = set()
            for hit in [*sci_hits, *tav_hits]:
                url = _web_url(hit.url)
                if not url or url in seen_urls:
                    continue
                seen_urls.add(url)
                merged_hits.append(hit)

            # Prioritize official domains & Indian Kanoon before resolving full documents
            class_rank = {
                "OFFICIAL_PRIMARY": 0,
                "AUTHORIZED_REPOSITORY": 1,
                "SECONDARY_SOURCE": 2,
                "UNVERIFIED": 3,
            }
            merged_hits.sort(
                key=lambda h: (
                    class_rank.get(classify_source_domain(h.url), 3),
                    -float((h.raw or {}).get("score") or 0.0),
                )
            )

            sem = asyncio.Semaphore(5)
            resolve_targets = merged_hits[:5]

            async def _resolve_one(hit: Any):
                async with sem:
                    return hit, await resolver.resolve_and_extract(
                        hit.url, title=hit.title, snippet=hit.snippet
                    )

            resolved_pairs = await asyncio.gather(
                *(_resolve_one(h) for h in resolve_targets),
                return_exceptions=True,
            )

            bg_index_docs = []
            for pair in resolved_pairs:
                if isinstance(pair, Exception):
                    continue
                hit, doc = pair
                if doc.retrieval_status in {"VERIFIED", "PARTIALLY_EXTRACTED"} and doc.full_text.strip():
                    try:
                        # Persist immediately to PostgreSQL + Storage; defer Qdrant embedding to background task
                        await resolver.persist_document(db, doc)
                        bg_index_docs.append(doc)
                    except Exception as exc:
                        logger.warning("Failed persisting resolved doc %s: %s", doc.original_url, exc)

                readable = doc.retrieval_status in {"VERIFIED", "PARTIALLY_EXTRACTED"} and bool(doc.full_text.strip())
                category = (
                    "supreme_court"
                    if (doc.court or "").lower().find("supreme court") >= 0 or "sci.gov.in" in doc.source_domain
                    else ("statute" if "indiacode" in doc.source_domain else "judgment")
                )
                results.append({
                    "doc_id": doc.doc_id,
                    "title": doc.title or hit.title or doc.original_url,
                    "category": category,
                    "court_or_authority": doc.court or doc.source_domain or "External Legal Source",
                    "citation_or_number": doc.citation or doc.case_number,
                    "case_number": doc.case_number,
                    "judgment_date": doc.judgment_date or hit.publication_date,
                    "bench": doc.bench,
                    "source_url": doc.original_url,
                    "resolved_document_url": doc.resolved_document_url,
                    "official_reference_url": clean_official_reference_url(doc.resolved_document_url or doc.original_url),
                    "source_domain": doc.source_domain,
                    "source_classification": doc.source_classification,
                    "retrieval_status": doc.retrieval_status,
                    "availability_message": doc.availability_message,
                    "verification_status": (
                        "VERIFIED_OFFICIAL" if doc.source_classification == "OFFICIAL_PRIMARY" and doc.retrieval_status == "VERIFIED"
                        else "VERIFIED_AUTHORIZED" if doc.source_classification == "AUTHORIZED_REPOSITORY" and doc.retrieval_status == "VERIFIED"
                        else "SECONDARY_SOURCE" if doc.source_classification == "SECONDARY_SOURCE"
                        else "UNVERIFIED_WEB"
                    ),
                    "completeness_status": (
                        "COMPLETE_FULL_TEXT" if doc.retrieval_status == "VERIFIED"
                        else "PARTIAL_TEXT" if doc.retrieval_status == "PARTIALLY_EXTRACTED"
                        else "SNIPPET_ONLY" if hit.snippet
                        else "UNAVAILABLE"
                    ),
                    "mime_type": doc.mime_type,
                    "page_count": doc.page_count,
                    "has_readable_document": readable,
                    "has_original_file": bool(doc.storage_path),
                    "reader_url": f"/api/v1/library/documents/{doc.doc_id}" if readable else None,
                    "file_url": f"/api/v1/library/documents/{doc.doc_id}/file" if doc.storage_path else None,
                    "excerpt": (doc.full_text[:1200] if readable else (hit.snippet or doc.availability_message))[:1200],
                    "full_text": doc.full_text if readable else None,
                    "source_kind": "web",
                    "score": (hit.raw or {}).get("score"),
                    "processing_errors": doc.processing_errors,
                })

            if bg_index_docs:
                async def _index_bg(docs_to_index):
                    qs, es, ks = await _ensure_indexing_services(request)
                    for d in docs_to_index:
                        try:
                            await resolver._index_document_chunks(
                                d,
                                qdrant_store=qs,
                                embedding_service=es,
                                keyword_search=ks,
                            )
                        except Exception as bg_exc:
                            logger.debug("Background Qdrant indexing error: %s", bg_exc)

                asyncio.create_task(_index_bg(bg_index_docs))

            # Include any remaining un-resolved hits transparently as DISCOVERED/UNAVAILABLE metadata
            for hit in merged_hits[5:]:
                url = _web_url(hit.url)
                if not url:
                    continue
                src_class = classify_source_domain(url)
                host = (urlparse(url).hostname or "").lower()
                results.append({
                    "doc_id": make_doc_id(url),
                    "title": hit.title or url,
                    "category": "judgment",
                    "court_or_authority": host or "External Legal Source",
                    "citation_or_number": None,
                    "source_url": url,
                    "resolved_document_url": None,
                    "official_reference_url": clean_official_reference_url(url),
                    "source_domain": host,
                    "source_classification": src_class,
                    "retrieval_status": "DISCOVERED",
                    "availability_message": "Document not yet downloaded; click to retrieve original document.",
                    "verification_status": "UNVERIFIED_WEB",
                    "completeness_status": "SNIPPET" if hit.snippet else "METADATA_ONLY",
                    "has_readable_document": False,
                    "has_original_file": False,
                    "excerpt": (hit.snippet or "")[:600],
                    "full_text": None,
                    "source_kind": "web",
                    "score": (hit.raw or {}).get("score"),
                })
        except Exception as exc:
            logger.warning("Live Tavily legal search failed: %s", exc, exc_info=True)
            warnings.append("Live web search encountered an error; showing other available sources.")

    async def search_ecourts() -> None:
        client = get_ecourts_client(request)
        if not client.config.is_available:
            return

        async def cases() -> None:
            try:
                page = await client.search_cases(query, page_size=min(limit, client.config.max_page_size))
                order_candidates = [r for r in page.cases if (r.order_count or 0) > 0 or (r.judgment_count or 0) > 0][:3]
                resolved_ecourts: dict[str, Any] = {}
                if order_candidates:
                    ec_docs = await asyncio.gather(
                        *(resolver.resolve_ecourts_case(client, r.cnr) for r in order_candidates if r.cnr),
                        return_exceptions=True,
                    )
                    for r, ec_doc in zip([c for c in order_candidates if c.cnr], ec_docs):
                        if not isinstance(ec_doc, Exception) and ec_doc.retrieval_status in {"VERIFIED", "PARTIALLY_EXTRACTED"}:
                            try:
                                await resolver.persist_document(db, ec_doc)
                            except Exception:
                                pass
                            resolved_ecourts[r.cnr] = ec_doc

                for record in page.cases:
                    raw = record.raw_source or {}
                    parties = " v. ".join(part for part in (
                        ", ".join(record.petitioners), ", ".join(record.respondents)
                    ) if part)
                    title = raw.get("caseTitle") or raw.get("title") or " — ".join(
                        part for part in (parties, record.case_type or "Court record") if part
                    )
                    cnr = record.cnr
                    ec_doc = resolved_ecourts.get(cnr or "")
                    if ec_doc is not None:
                        results.append({
                            "doc_id": ec_doc.doc_id,
                            "title": ec_doc.title or title,
                            "category": "court_orders",
                            "court_or_authority": ec_doc.court or record.court_name or "eCourts Partner Record",
                            "citation_or_number": cnr,
                            "case_number": ec_doc.case_number,
                            "judgment_date": ec_doc.judgment_date or record.decision_date,
                            "bench": ec_doc.bench,
                            "source_url": ec_doc.original_url,
                            "official_reference_url": clean_official_reference_url(ec_doc.original_url),
                            "source_domain": "webapi.ecourtsindia.com",
                            "source_classification": "AUTHORIZED_REPOSITORY",
                            "retrieval_status": ec_doc.retrieval_status,
                            "availability_message": ec_doc.availability_message,
                            "verification_status": "VERIFIED_AUTHORIZED",
                            "completeness_status": "COMPLETE_FULL_TEXT" if ec_doc.retrieval_status == "VERIFIED" else "PARTIAL_TEXT",
                            "mime_type": ec_doc.mime_type,
                            "page_count": ec_doc.page_count,
                            "has_readable_document": bool(ec_doc.full_text.strip()),
                            "has_original_file": bool(ec_doc.storage_path),
                            "reader_url": f"/api/v1/library/documents/{ec_doc.doc_id}",
                            "file_url": f"/api/v1/library/documents/{ec_doc.doc_id}/file" if ec_doc.storage_path else None,
                            "excerpt": ec_doc.full_text[:1200],
                            "full_text": ec_doc.full_text,
                            "source_kind": "ecourts_case",
                        })
                        continue

                    url = clean_official_reference_url(
                        f"https://services.ecourts.gov.in/ecourtindia_v6/?cnr={cnr}" if cnr else None
                    )
                    has_orders = bool((record.order_count or 0) > 0 or (record.judgment_count or 0) > 0)
                    results.append({
                        "doc_id": f"ecourts:case:{cnr or record.id or title}",
                        "title": title,
                        "category": "related_cases",
                        "court_or_authority": record.court_name or "eCourts Partner Record",
                        "citation_or_number": cnr,
                        "judgment_date": record.decision_date,
                        "source_url": url,
                        "official_reference_url": url,
                        "source_domain": "webapi.ecourtsindia.com",
                        "source_classification": "AUTHORIZED_REPOSITORY",
                        "retrieval_status": "DISCOVERED" if has_orders else "UNAVAILABLE",
                        "availability_message": (
                            "Order document available; click to retrieve original PDF/text."
                            if has_orders
                            else "Original document content is not available from the connected source."
                        ),
                        "verification_status": "PROVIDER_RECORD",
                        "completeness_status": "METADATA_ONLY",
                        "has_readable_document": False,
                        "has_original_file": False,
                        "excerpt": "; ".join(record.acts_and_sections[:6]) or "Case metadata record (no order document attached).",
                        "full_text": None,
                        "source_kind": "ecourts_case",
                    })
                warnings.extend(page.warnings)
            except Exception as exc:
                logger.warning("eCourts case search failed: %s", type(exc).__name__)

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
                        "category": "statute",
                        "court_or_authority": "eCourts / India Code",
                        "citation_or_number": str(section) if section else None,
                        "source_url": url,
                        "official_reference_url": url,
                        "source_domain": "indiacode.nic.in",
                        "source_classification": "AUTHORIZED_REPOSITORY",
                        "retrieval_status": "VERIFIED" if text else "DISCOVERED",
                        "availability_message": "Verified statutory text." if text else "Metadata only.",
                        "verification_status": "PROVIDER_RECORD",
                        "completeness_status": "FULL_TEXT" if text else "METADATA_ONLY",
                        "has_readable_document": bool(text),
                        "has_original_file": False,
                        "excerpt": text[:700],
                        "full_text": text or None,
                        "source_kind": "ecourts_statute",
                    })
            except Exception as exc:
                logger.warning("eCourts legislation search failed: %s", type(exc).__name__)

        await asyncio.gather(cases(), statutes())

    await asyncio.gather(search_and_resolve_web(), search_ecourts())

    class_rank = {
        "OFFICIAL_PRIMARY": 0,
        "AUTHORIZED_REPOSITORY": 1,
        "SECONDARY_SOURCE": 2,
        "UNVERIFIED": 3,
    }
    status_rank = {"VERIFIED": 0, "PARTIALLY_EXTRACTED": 1, "DISCOVERED": 2, "UNAVAILABLE": 3, "FAILED": 4}
    results.sort(
        key=lambda item: (
            status_rank.get(item.get("retrieval_status", ""), 4),
            class_rank.get(item.get("source_classification", ""), 3),
        )
    )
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
            "doc_id": item.doc_id,
            "title": item.title,
            "category": item.category,
            "court_or_authority": item.court_or_authority,
            "citation_or_number": item.citation_or_number,
            "case_number": getattr(item, "case_number", None),
            "judgment_date": item.publication_date,
            "bench": getattr(item, "bench", None),
            "source_url": item.original_url or item.source_url,
            "resolved_document_url": getattr(item, "resolved_document_url", None) or item.source_url,
            "official_reference_url": clean_official_reference_url(item.source_url),
            "source_domain": getattr(item, "source_domain", None),
            "source_classification": getattr(item, "source_classification", "UNVERIFIED"),
            "retrieval_status": getattr(item, "retrieval_status", "VERIFIED" if item.full_text else "DISCOVERED"),
            "availability_message": (item.metadata_json or {}).get("availability_message") or ("Extracted successfully." if item.full_text else "Metadata only."),
            "verification_status": item.verification_status,
            "completeness_status": item.completeness_status,
            "mime_type": getattr(item, "mime_type", None),
            "page_count": getattr(item, "page_count", None),
            "has_readable_document": bool((item.full_text or "").strip()),
            "has_original_file": bool(getattr(item, "storage_path", None)),
            "reader_url": f"/api/v1/library/documents/{item.doc_id}" if (item.full_text or "").strip() else None,
            "file_url": f"/api/v1/library/documents/{item.doc_id}/file" if getattr(item, "storage_path", None) else None,
            "excerpt": (item.full_text or "")[:700],
            "full_text": item.full_text,
            "source_kind": "verified_catalog",
        }
        for item in records
    ]
    warnings: list[str] = []
    if include_web and not private_case:
        live, live_warnings = await _live_sources(query, request, db, limit)
        results.extend(live)
        warnings.extend(live_warnings)
    elif private_case:
        warnings.append("External search was skipped because this is a private case; its query stayed within the workspace.")

    seen: set[str] = set()
    unique = []
    for item in results:
        key = item.get("doc_id") or item.get("source_url")
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        unique.append(item)

    answer = None
    evidence = [
        {"title": item["title"], "url": item.get("official_reference_url") or item.get("source_url"), "text": (item.get("full_text") or item.get("excerpt") or "")[:4000]}
        for item in unique
        if item.get("has_readable_document") and (item.get("full_text") or item.get("excerpt"))
    ][:10]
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
