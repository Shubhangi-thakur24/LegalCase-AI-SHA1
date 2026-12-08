"""API endpoints for verified legal content stored in the library catalog."""

from __future__ import annotations

import asyncio
from functools import lru_cache
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
from urllib.parse import quote, urlparse

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.dependencies import get_current_user
from backend.database.models import User
from backend.database.models.library_catalog import LibraryCatalogDocument
from backend.database.session import get_db
from backend.legal_research.ingestion_service import content_ingestion_pipeline
from backend.legal_research.open_law_service import (
    VERIFIED_STATUSES,
    search_verified_catalog,
)
from backend.services.ecourts_factory import get_ecourts_client
from backend.web_research.security import clean_official_reference_url

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/library/content",
    tags=["Legal Repository Content"],
)


def _catalog_item(record: LibraryCatalogDocument) -> Dict[str, Any]:
    meta = record.metadata_json or {}
    full_text = (record.full_text or "").strip()
    source_classification = getattr(record, "source_classification", None) or (
        "OFFICIAL_PRIMARY"
        if record.verification_status == "VERIFIED_OFFICIAL"
        else ("AUTHORIZED_REPOSITORY" if record.verification_status == "VERIFIED_AUTHORIZED" else "SECONDARY_SOURCE")
    )
    retrieval_status = getattr(record, "retrieval_status", None) or (
        "VERIFIED"
        if full_text and record.completeness_status == "COMPLETE_FULL_TEXT"
        else ("PARTIALLY_EXTRACTED" if full_text else "UNAVAILABLE")
    )
    has_file = bool(getattr(record, "storage_path", None))
    has_readable = bool(full_text) or (has_file and getattr(record, "mime_type", None) == "application/pdf")
    availability_message = meta.get("availability_message") or (
        "Original document content extracted and verified."
        if has_readable
        else "Original document content is not available from the connected source."
    )
    return {
        "doc_id": record.doc_id,
        "title": record.title,
        "category": record.category,
        "sub_category": record.sub_category,
        "court_or_authority": record.court_or_authority,
        "citation_or_number": record.citation_or_number,
        "neutral_citation": record.citation_or_number,
        "publication_date": record.publication_date,
        "source_url": clean_official_reference_url(record.source_url),
        "copyright_license": record.copyright_license,
        "verification_status": record.verification_status,
        "completeness_status": record.completeness_status,
        "source_classification": source_classification,
        "retrieval_status": retrieval_status,
        "availability_message": availability_message,
        "has_readable_document": has_readable,
        "has_original_file": has_file,
        "mime_type": getattr(record, "mime_type", None),
        "page_count": getattr(record, "page_count", None),
        "excerpt": full_text[:360],
        "full_text": record.full_text,
        "metadata": meta,
    }


def _repository_item(record: LibraryCatalogDocument) -> Dict[str, Any]:
    item = _catalog_item(record)
    return {
        **item,
        "id": item["doc_id"],
        "citation": item["citation_or_number"],
        "court": item["court_or_authority"],
        "date": item["publication_date"],
        "status": item["verification_status"],
        "headnotes": item["excerpt"],
        "material_type": item["category"].upper(),
    }


@router.get("/search")
async def search_legal_materials(
    query: Optional[str] = Query(None, description="Search term, citation, or legal keywords"),
    category: Optional[str] = Query(None, description="Filter by catalog category"),
    court: Optional[str] = Query(None, description="Filter by court name"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by verification status"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    normalized_category = {
        "high_court": "high_courts",
        "statutes": "bare_acts",
    }.get((category or "").strip().lower(), (category or "").strip().lower())
    records, total = await search_verified_catalog(
        db,
        query,
        category=normalized_category or None,
        court=court,
        verification_status=status_filter,
        limit=limit,
        offset=offset,
    )
    return {"total": total, "limit": limit, "offset": offset, "items": [_repository_item(r) for r in records]}


@router.get("/acts")
async def list_bare_acts(
    category: Optional[str] = Query(None, description="Filter by jurisdiction"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    records, _ = await search_verified_catalog(
        db, categories=["bare_acts"], sub_category=category, limit=500
    )
    acts: Dict[str, Dict[str, Any]] = {}
    for record in records:
        act_id = str((record.metadata_json or {}).get("act_id") or record.doc_id)
        title = record.title.split(" — Section ", 1)[0]
        act = acts.setdefault(
            act_id,
            {
                "id": act_id,
                "title": title,
                "category": record.sub_category,
                "source_url": clean_official_reference_url(record.source_url),
                "verification_status": record.verification_status,
                "completeness_status": record.completeness_status,
            },
        )
        if not act["source_url"]:
            act["source_url"] = clean_official_reference_url(record.source_url)
    return list(acts.values())


@router.get("/acts/{act_id}")
async def get_bare_act_detail(
    act_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    records, _ = await search_verified_catalog(
        db, categories=["bare_acts"], act_id=act_id, limit=500
    )
    if not records:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bare Act with ID '{act_id}' not found in the verified catalog.",
        )
    sections = [
        {
            "number": (r.metadata_json or {}).get("section_number"),
            "title": (r.metadata_json or {}).get("section_title"),
            "text": r.full_text,
            "source_url": clean_official_reference_url(r.source_url),
        }
        for r in records
    ]
    return {
        "id": act_id,
        "title": records[0].title.split(" — Section ", 1)[0],
        "source_url": clean_official_reference_url(records[0].source_url),
        "verification_status": records[0].verification_status,
        "sections": sections,
    }


@router.get("/acts/{act_id}/sections/{section_number}")
async def get_bare_act_section(
    act_id: str,
    section_number: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    records, _ = await search_verified_catalog(
        db, categories=["bare_acts"], act_id=act_id, limit=500
    )
    record = next(
        (r for r in records if str((r.metadata_json or {}).get("section_number")) == section_number),
        None,
    )
    if not record or not clean_official_reference_url(record.source_url):
        raise HTTPException(status_code=404, detail="Verified statute section not found.")
    metadata = record.metadata_json or {}
    return {
        "actId": act_id,
        "actTitle": record.title.split(" — Section ", 1)[0],
        "sectionNumber": section_number,
        "sectionTitle": metadata.get("section_title") or record.title,
        "text": record.full_text,
        "sourceUrl": clean_official_reference_url(record.source_url),
        "corpus": record.court_or_authority or record.sub_category or "Open India Law",
        "verificationStatus": record.verification_status,
    }


async def _list_category(
    db: AsyncSession,
    category: str,
    query: Optional[str] = None,
    sub_category: Optional[str] = None,
) -> List[Dict[str, Any]]:
    records, _ = await search_verified_catalog(
        db, query, categories=[category], sub_category=sub_category, limit=100
    )
    return [_repository_item(record) for record in records]


@router.get("/books")
async def list_law_books(
    subject: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    return await _list_category(db, "law_books", sub_category=subject)


@router.get("/papers")
async def list_scholarly_papers(
    query: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    return await _list_category(db, "scholarly", query)


@router.get("/commentaries")
async def list_legal_commentaries(
    category: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    return await _list_category(db, "commentaries", sub_category=category)


@router.get("/history")
async def list_legal_history(
    category: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    return await _list_category(db, "legal_history", sub_category=category)


@router.get("/coverage")
@router.get("/admin/stats")
async def get_content_coverage_stats(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    from backend.core.dependencies import SUPER_ADMIN_ROLE

    if (user.role or "").strip().upper() != SUPER_ADMIN_ROLE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super-administrator access is required.",
        )
    stmt = (
        select(
            LibraryCatalogDocument.category,
            LibraryCatalogDocument.completeness_status,
            func.count(LibraryCatalogDocument.id),
        )
        .where(
            LibraryCatalogDocument.verification_status.in_(VERIFIED_STATUSES),
            LibraryCatalogDocument.source_url.is_not(None),
            LibraryCatalogDocument.source_identifier.not_like("ebook:%"),
            LibraryCatalogDocument.source_identifier.not_like("src_%"),
        )
        .group_by(
            LibraryCatalogDocument.category,
            LibraryCatalogDocument.completeness_status,
        )
    )
    result = await db.execute(stmt)
    categories: Dict[str, Dict[str, int]] = {}
    for category, completeness, count in result.all():
        stats = categories.setdefault(category, {"total": 0, "complete_full_text": 0})
        stats["total"] += count
        if completeness == "COMPLETE_FULL_TEXT":
            stats["complete_full_text"] += count
    return {"categories": categories, "total_verified": sum(c["total"] for c in categories.values())}


@router.post("/ingest/batch")
async def ingest_document_batch(
    payload: Dict[str, Any],
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    documents = payload.get("documents", [])
    if not isinstance(documents, list):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payload must contain a 'documents' list.",
        )
    return content_ingestion_pipeline.ingest_batch(documents)


def _unpack_ecourts_markdown(payload: Dict[str, Any]) -> tuple[str, bool]:
    """Extract markdownContent and detect available orders across nested eCourts dict/list payloads."""
    case_data = payload.get("courtCaseData") if isinstance(payload.get("courtCaseData"), dict) else payload
    files_container = payload.get("files") or case_data.get("files") or []
    file_items = (
        files_container.get("files")
        if isinstance(files_container, dict)
        else (files_container if isinstance(files_container, list) else [])
    )
    fallback_docs = payload.get("documents") or case_data.get("documents") or []
    orders = [
        *(case_data.get("judgmentOrders") or payload.get("judgmentOrders") or []),
        *(case_data.get("interimOrders") or payload.get("interimOrders") or []),
    ]
    parts = [
        str(entry.get("markdownContent")).strip()
        for entry in [*(file_items or []), *(fallback_docs or []), *orders]
        if isinstance(entry, dict) and str(entry.get("markdownContent") or "").strip()
    ]
    has_orders = any(
        isinstance(o, dict) and bool(o.get("orderUrl") or o.get("filename") or o.get("fileName"))
        for o in orders
    ) or bool(file_items)
    return "\n\n".join(parts), has_orders


def _ecourts_case_item(case: Any, *, category: str = "ecourts") -> Dict[str, Any]:
    title_parts = [p for p in [" vs ".join(filter(None, [", ".join(case.petitioners[:2]), ", ".join(case.respondents[:2])])), case.registration_number or case.case_type] if p]
    title = " — ".join(title_parts) if title_parts else (case.cnr or "Court Case Record")
    raw = case.raw_source or {}
    body, has_nested_orders = _unpack_ecourts_markdown(raw)
    has_orders = bool(
        has_nested_orders
        or (getattr(case, "order_count", 0) or 0) > 0
        or (getattr(case, "judgment_count", 0) or 0) > 0
    )
    retrieval_status = "VERIFIED" if body else ("DISCOVERED" if has_orders else "UNAVAILABLE")
    availability_message = (
        "Original court order content extracted via eCourtsIndia Partner API."
        if body
        else (
            "Order document available; open reader to retrieve original PDF/text."
            if has_orders
            else "Original document content is not available from the connected source."
        )
    )
    return {
        "doc_id": f"ecourts:case:{case.cnr or case.id}",
        "title": title[:500],
        "category": category,
        "sub_category": case.case_type or "court_case",
        "court_or_authority": case.court_name or "eCourts Partner Record",
        "citation_or_number": case.cnr or case.registration_number,
        "neutral_citation": case.cnr or case.registration_number,
        "publication_date": case.decision_date or case.filing_date or (str(case.filing_year) if case.filing_year else None),
        "source_url": (
            f"https://services.ecourts.gov.in/ecourtindia_v6/?cnr={quote(case.cnr, safe='')}"
            if case.cnr else None
        ),
        "copyright_license": "eCourtsIndia partner source; see provider terms",
        "verification_status": "VERIFIED_AUTHORIZED",
        "completeness_status": "COMPLETE_FULL_TEXT" if body else "METADATA_ONLY",
        "source_classification": "AUTHORIZED_REPOSITORY",
        "retrieval_status": retrieval_status,
        "availability_message": availability_message,
        "has_readable_document": bool(body) or has_orders,
        "has_original_file": False,
        "mime_type": None,
        "page_count": None,
        "excerpt": body[:360] if body else availability_message,
        "full_text": body or None,
        "metadata": {
            "source_provider": "ecourts",
            "provider_class": "third_party_partner",
            "cnr": case.cnr,
            "case_number": case.registration_number or case.filing_number,
            "decision_date": case.decision_date,
            "judges": case.judges,
            "acts_referenced": case.acts_and_sections,
            "content_mode": "FULL_TEXT" if body else "METADATA_ONLY",
            "availability_message": availability_message,
        },
    }


_CATEGORY_ALIASES: Dict[str, str] = {
    "high_court": "high_courts",
    "district_court": "district_courts",
    "statutes": "bare_acts",
    "laws": "bare_acts",
    "orders": "court_orders",
    "ebooks": "law_books",
    "research": "scholarly",
    "research_papers": "scholarly",
    "articles": "legal_articles",
    "citations": "case_citations",
}

_ACT_SHORTCUTS: Dict[str, str] = {
    "bns": "Bharatiya Nyaya Sanhita",
    "bnss": "Bharatiya Nagarik Suraksha Sanhita",
    "bsa": "Bharatiya Sakshya Adhiniyam",
    "ipc": "Indian Penal Code",
    "crpc": "Code of Criminal Procedure",
    "evidence_act": "Indian Evidence Act",
}

_DEFAULT_CATEGORY_QUERIES: Dict[str, str] = {
    "supreme_court": "Supreme Court of India judgment",
    "high_courts": "High Court India judgment",
    "district_courts": "District Court order",
    "judgments": "Indian court judgment",
    "court_orders": "court order judgment",
    "bare_acts": "Indian Penal Code section",
    "scholarly": "constitutional law",
    "legal_articles": "Indian legal article analysis court judgment",
    "case_citations": "AIR SCC Supreme Court citation",
    "related_cases": "Supreme Court High Court precedent",
    **_ACT_SHORTCUTS,
}


async def _search_catalog_inclusive(
    db: AsyncSession,
    query: Optional[str],
    *,
    category: Optional[str] = None,
    categories: Optional[list[str]] = None,
    subject: Optional[str] = None,
    court: Optional[str] = None,
    year: Optional[int] = None,
    source_prefix: Optional[str] = None,
    limit: int = 24,
    offset: int = 0,
) -> tuple[list[LibraryCatalogDocument], int]:
    """Search persisted catalog documents (official, authorized, and reputable secondary)."""
    stmt = select(LibraryCatalogDocument).where(
        LibraryCatalogDocument.verification_status.in_(
            (*VERIFIED_STATUSES, "VERIFIED_REPUTABLE_SECONDARY")
        ),
        LibraryCatalogDocument.source_url.is_not(None),
        LibraryCatalogDocument.source_identifier.not_like("ebook:%"),
        LibraryCatalogDocument.source_identifier.not_like("src_%"),
    )
    if source_prefix:
        stmt = stmt.where(LibraryCatalogDocument.source_identifier.like(f"{source_prefix}%"))
    if categories:
        stmt = stmt.where(LibraryCatalogDocument.category.in_(categories))
    elif category:
        stmt = stmt.where(LibraryCatalogDocument.category == category)
    if subject:
        stmt = stmt.where(LibraryCatalogDocument.sub_category.ilike(subject.strip()))
    if court:
        stmt = stmt.where(LibraryCatalogDocument.court_or_authority.ilike(f"%{court.strip()}%"))
    if year is not None:
        stmt = stmt.where(LibraryCatalogDocument.publication_date == str(year))

    cleaned_query = (query or "").strip()
    if cleaned_query:
        terms = re.findall(r"[\w]+", cleaned_query, flags=re.UNICODE)
        if terms:
            fields = (
                LibraryCatalogDocument.title,
                LibraryCatalogDocument.citation_or_number,
                LibraryCatalogDocument.court_or_authority,
                LibraryCatalogDocument.full_text,
            )
            stmt = stmt.where(
                and_(*(or_(*(f.ilike(f"%{t}%", escape="\\") for f in fields)) for t in terms[:10]))
            )

    total = int((await db.execute(select(func.count()).select_from(stmt.order_by(None).subquery()))).scalar_one() or 0)
    rows = (
        await db.execute(
            stmt.order_by(LibraryCatalogDocument.updated_at.desc()).limit(limit).offset(offset)
        )
    ).scalars().all()
    return list(rows), total


async def _search_scholarly_live(query: str, subject: Optional[str], limit: int) -> tuple[list[Dict[str, Any]], list[str]]:
    from backend.web_research.bootstrap import build_registry

    connector = build_registry().get("ijfmr")
    if connector is None:
        return [], ["The open-access paper source is not configured."]
    hits, warnings = await connector.search(" ".join(filter(None, [query.strip(), (subject or "").strip()])), top_k=20)
    terms = {term for term in re.findall(r"[a-z0-9]+", f"{query} {subject or ''}".lower()) if len(term) > 2 and term not in {"the", "and", "for", "with", "from", "what", "does", "that", "this", "about", "how", "under", "between", "into", "are", "law"}}
    if len(terms) > 1:
        hits = [hit for hit in hits if sum(term in hit.title.lower() for term in terms) >= 2]
    return [
        {
            "doc_id": f"ijfmr:{hit.raw.get('paper_id') or hit.url}",
            "title": hit.title,
            "category": "scholarly",
            "sub_category": subject,
            "court_or_authority": "IJFMR publisher record",
            "citation_or_number": None,
            "neutral_citation": None,
            "publication_date": hit.publication_date,
            "source_url": hit.url,
            "copyright_license": "Publisher terms apply; full text not copied",
            "verification_status": "PUBLISHER_METADATA",
            "completeness_status": "METADATA_ONLY",
            "source_classification": "SECONDARY_SOURCE",
            "retrieval_status": "DISCOVERED" if hit.url else "UNAVAILABLE",
            "availability_message": "Publisher record discovered; open reader to resolve source document.",
            "has_readable_document": bool(hit.url),
            "has_original_file": False,
            "excerpt": None,
            "full_text": None,
            "metadata": {"source_provider": "ijfmr", "content_mode": "METADATA_ONLY"},
        }
        for hit in hits[:limit]
    ], warnings


async def _search_ecourts_live(
    request: Request,
    query: Optional[str],
    court: Optional[str],
    limit: int,
    offset: int,
    *,
    db: Optional[AsyncSession] = None,
    category: str = "ecourts",
    resolve_top: bool = False,
) -> tuple[list[Dict[str, Any]], int, list[str]]:
    client = get_ecourts_client(request)
    if not client.config.is_available:
        return [], 0, ["The eCourts live source is not configured."]
    effective_query = " ".join(part for part in [(query or "").strip(), (court or "").strip()] if part) or "court"
    page_size = max(1, min(limit, client.config.max_page_size, 20))
    page_number = (offset // page_size) + 1
    try:
        res = await client.search_cases(query=effective_query, page_size=page_size, page_number=page_number)
        resolved_by_cnr: dict[str, Dict[str, Any]] = {}
        if resolve_top and res.cases:
            from backend.services.document_resolution import DocumentResolutionService

            resolver = DocumentResolutionService()
            candidates = [c for c in res.cases if c.cnr and ((c.order_count or 0) > 0 or (c.judgment_count or 0) > 0)][:2]
            if not candidates:
                candidates = [c for c in res.cases if c.cnr][:1]
            resolved_docs = await asyncio.gather(
                *(resolver.resolve_ecourts_case(client, c.cnr) for c in candidates if c.cnr),
                return_exceptions=True,
            )
            for c, resolved in zip(candidates, resolved_docs):
                if isinstance(resolved, Exception) or resolved.retrieval_status not in {"VERIFIED", "PARTIALLY_EXTRACTED"}:
                    continue
                if db is not None:
                    try:
                        await resolver.persist_document(db, resolved)
                    except Exception:
                        pass
                resolved_by_cnr[c.cnr] = {
                    **_ecourts_case_item(c, category=category),
                    "doc_id": resolved.doc_id,
                    "title": resolved.title or c.cnr,
                    "court_or_authority": resolved.court or c.court_name or "eCourts Partner Record",
                    "case_number": resolved.case_number,
                    "publication_date": resolved.judgment_date or c.decision_date,
                    "retrieval_status": resolved.retrieval_status,
                    "completeness_status": "COMPLETE_FULL_TEXT" if resolved.retrieval_status == "VERIFIED" else "PARTIAL_TEXT",
                    "availability_message": resolved.availability_message,
                    "has_readable_document": bool(resolved.full_text.strip()),
                    "has_original_file": bool(resolved.storage_path),
                    "mime_type": resolved.mime_type,
                    "page_count": resolved.page_count,
                    "excerpt": resolved.full_text[:360] if resolved.full_text else resolved.availability_message,
                    "full_text": resolved.full_text or None,
                }
        items = [resolved_by_cnr.get(c.cnr or "") or _ecourts_case_item(c, category=category) for c in res.cases]
        return items, int(res.total_results or len(items)), []
    except Exception as exc:
        logger.warning("Live eCourts library search failed: %s", exc)
        return [], 0, ["The eCourts live search failed. Try again later."]


async def _enrich_from_web(
    db: AsyncSession,
    *,
    query: str,
    category: str,
    limit: int,
) -> list[Dict[str, Any]]:
    """Use Tavily Search + DocumentResolutionService to populate live category results when DB is sparse."""
    settings = get_settings()
    if not settings.web_search_enabled:
        return []
    from backend.services.document_resolution import DocumentResolutionService
    from backend.web_research.connectors.duckduckgo import DuckDuckGoConnector
    from backend.web_research.connectors.google_search import GoogleSearchConnector
    from backend.web_research.connectors.tavily_search import TavilySearchConnector

    domain_scoped = category in {"supreme_court", "high_courts", "bare_acts"} or category in _ACT_SHORTCUTS
    raw_hits = []
    connector = TavilySearchConnector()
    if connector._resolve_api_key():
        raw_hits, _ = await connector.search(
            query,
            top_k=min(max(limit, 4), 8),
            prioritize_official=domain_scoped,
        )
        if not raw_hits and domain_scoped:
            raw_hits, _ = await connector.search(query, top_k=min(max(limit, 4), 8), prioritize_official=False)
    if not raw_hits:
        for fallback in (GoogleSearchConnector(enabled=True), DuckDuckGoConnector(enabled=True)):
            raw_hits, _ = await fallback.search(query, top_k=min(max(limit, 4), 8))
            if raw_hits:
                break
    if not raw_hits:
        return []

    resolver = DocumentResolutionService()
    resolved_items: list[Dict[str, Any]] = []
    # Resolve up to 2 top URLs inline so users get real verified text immediately without long waits
    top_hits = raw_hits[:2]
    resolved_list = await asyncio.gather(
        *(resolver.resolve_and_extract(h.url, title=h.title, snippet=h.snippet) for h in top_hits if h.url),
        return_exceptions=True,
    )
    resolved_by_url: dict[str, Any] = {}
    for h, res in zip(top_hits, resolved_list):
        if not isinstance(res, Exception):
            try:
                await resolver.persist_document(db, res)
            except Exception as exc:
                logger.warning("Persist enriched catalog doc failed for %s: %s", h.url, exc)
            resolved_by_url[h.url] = res

    for h in raw_hits[:limit]:
        hit_domain = (urlparse(h.url).hostname or "").lower()
        res = resolved_by_url.get(h.url)
        if res is not None:
            has_readable = bool(res.full_text.strip()) or (bool(res.storage_path) and res.mime_type == "application/pdf")
            resolved_items.append({
                "doc_id": res.doc_id,
                "title": res.title or h.title,
                "category": category,
                "sub_category": res.resource_kind.lower(),
                "court_or_authority": res.court or hit_domain or "External Legal Source",
                "citation_or_number": res.citation or res.case_number,
                "neutral_citation": res.citation or res.case_number,
                "publication_date": res.judgment_date or h.publication_date,
                "source_url": clean_official_reference_url(res.resolved_document_url or res.original_url) or h.url,
                "source_classification": res.source_classification,
                "retrieval_status": res.retrieval_status,
                "availability_message": res.availability_message,
                "verification_status": (
                    "VERIFIED_OFFICIAL" if res.source_classification == "OFFICIAL_PRIMARY"
                    else ("VERIFIED_AUTHORIZED" if res.source_classification == "AUTHORIZED_REPOSITORY" else "VERIFIED_REPUTABLE_SECONDARY")
                ),
                "completeness_status": "COMPLETE_FULL_TEXT" if res.retrieval_status == "VERIFIED" else ("PARTIAL_TEXT" if has_readable else "METADATA_ONLY"),
                "has_readable_document": has_readable,
                "has_original_file": bool(res.storage_path),
                "mime_type": res.mime_type,
                "page_count": res.page_count,
                "excerpt": res.full_text[:360] if res.full_text else res.availability_message,
                "full_text": res.full_text or None,
                "metadata": {"source_provider": "tavily_resolved", "domain": hit_domain},
            })
        else:
            from backend.web_research.security import classify_source_domain

            cls = classify_source_domain(h.url)
            resolved_items.append({
                "doc_id": f"resolved:pending:{quote(h.url, safe='')}"[:250],
                "title": h.title or hit_domain or h.url,
                "category": category,
                "sub_category": "discovered_source",
                "court_or_authority": hit_domain or "External Legal Source",
                "citation_or_number": None,
                "neutral_citation": None,
                "publication_date": h.publication_date,
                "source_url": h.url,
                "source_classification": cls,
                "retrieval_status": "DISCOVERED",
                "availability_message": "Original source discovered; click Read Original Document to retrieve and extract.",
                "verification_status": "VERIFIED_OFFICIAL" if cls == "OFFICIAL_PRIMARY" else "VERIFIED_REPUTABLE_SECONDARY",
                "completeness_status": "METADATA_ONLY",
                "has_readable_document": True,
                "has_original_file": False,
                "excerpt": (h.snippet or "")[:360] or "Click Read Original Document to retrieve and extract the original document.",
                "full_text": None,
                "metadata": {"source_provider": "tavily_discovery", "domain": hit_domain, "source_url": h.url},
            })
    return resolved_items


@router.get("/open-law/search")
async def search_open_law_materials(
    request: Request,
    q: Optional[str] = Query(None, max_length=4000, description="Search term or citation"),
    query: Optional[str] = Query(None, max_length=4000, description="Alias search term or citation"),
    category: Optional[str] = Query(None, description="Filter by catalog category"),
    source: str = Query("all", description="all, open_india_law, ijfmr, or ecourtsindia"),
    subject: Optional[str] = Query(None, description="Filter by subject or jurisdiction"),
    court: Optional[str] = Query(None, description="Filter by court or authority"),
    year: Optional[int] = Query(None, description="Publication year"),
    limit: int = Query(24, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    source_id = source.strip().lower()
    if source_id not in {"all", "open_india_law", "ijfmr", "ecourtsindia"}:
        raise HTTPException(status_code=400, detail="Unsupported library source filter.")

    raw_search = (q if q is not None else query) or ""
    raw_cat = (category or "").strip().lower()
    normalized_category = _CATEGORY_ALIASES.get(raw_cat, raw_cat)

    if source_id == "ijfmr":
        normalized_category = "scholarly"
    elif source_id == "ecourtsindia" and not normalized_category:
        normalized_category = "ecourts"

    # Expand statutory shortcuts (bns, bnss, bsa, ipc, crpc, evidence_act)
    act_term = _ACT_SHORTCUTS.get(normalized_category)
    db_category = "bare_acts" if act_term else normalized_category
    effective_query = (
        f"{act_term} {raw_search}".strip()
        if act_term and raw_search.strip()
        else (act_term or raw_search.strip())
    )

    if normalized_category in {"ecourts", "district_courts", "court_orders"} and source_id != "open_india_law":
        ec_query = effective_query or _DEFAULT_CATEGORY_QUERIES.get(normalized_category, "court order")
        ec_court = court or ("District Court" if normalized_category == "district_courts" else None)
        ec_items, ec_total, warnings = await _search_ecourts_live(
            request, ec_query, ec_court, limit, offset,
            db=db, category=normalized_category, resolve_top=(offset == 0),
        )
        items: list[Dict[str, Any]] = list(ec_items)
        if source_id == "all" and len(items) < 5:
            cat_filter = ["court_orders", "judgments", "high_courts", "supreme_court"] if normalized_category == "court_orders" else None
            db_recs, db_total = await _search_catalog_inclusive(
                db, effective_query or None, categories=cat_filter, court=ec_court, limit=limit, offset=offset
            )
            seen_ids = {i["doc_id"] for i in items}
            seen_urls = {i.get("source_url") for i in items if i.get("source_url")}
            for rec in db_recs:
                ci = _catalog_item(rec)
                if ci["doc_id"] not in seen_ids:
                    seen_ids.add(ci["doc_id"])
                    if ci.get("source_url"):
                        seen_urls.add(ci["source_url"])
                    items.append(ci)
            if offset == 0 and len(items) < 5:
                try:
                    web_items = await _enrich_from_web(
                        db,
                        query=ec_query,
                        category=normalized_category,
                        limit=max(4, limit - len(items)),
                    )
                    for wi in web_items:
                        if wi.get("source_url") not in seen_urls and wi["doc_id"] not in seen_ids:
                            seen_urls.add(wi["source_url"])
                            seen_ids.add(wi["doc_id"])
                            items.append(wi)
                except Exception as exc:
                    logger.warning("Fallback web enrichment for %s skipped: %s", normalized_category, exc)
            ec_total = max(ec_total, db_total, len(items))
        return {"total": ec_total, "items": items[:limit], "warnings": warnings}

    categories_filter: Optional[list[str]] = None
    if db_category == "law_books":
        categories_filter = ["law_books", "commentaries", "legal_history"]
    elif db_category == "judgments":
        categories_filter = ["judgments", "supreme_court", "high_courts", "court_orders"]
    elif db_category in {"legal_articles", "case_citations", "related_cases", "all", ""}:
        categories_filter = None
        db_category = "" if db_category == "all" else db_category

    db_query = effective_query or None
    records: list[LibraryCatalogDocument] = []
    total = 0
    if source_id != "ijfmr":
        # Avoid filtering out everything when browsing synthetic UI tags without dedicated DB category rows
        query_cat = db_category if db_category in {"supreme_court", "high_courts", "bare_acts", "scholarly", "judgments", "tribunals", "regulations"} else None
        records, total = await _search_catalog_inclusive(
            db,
            db_query,
            categories=categories_filter,
            category=None if categories_filter else query_cat,
            subject=subject,
            court=court,
            year=year,
            source_prefix="open_india_law:" if source_id == "open_india_law" else None,
            limit=limit,
            offset=offset,
        )
    items = [_catalog_item(record) for record in records]
    known_urls = {item.get("source_url") for item in items if item.get("source_url")}
    known_ids = {item.get("doc_id") for item in items}
    warnings: list[str] = []

    if source_id != "open_india_law" and offset == 0 and len(items) < 5:
        live_query = effective_query or _DEFAULT_CATEGORY_QUERIES.get(normalized_category, "Supreme Court of India judgment")

        if normalized_category == "scholarly":
            live_items, s_warn = await _search_scholarly_live(live_query, subject, limit)
            warnings.extend(s_warn)
            for item in live_items:
                if item["source_url"] not in known_urls and item["doc_id"] not in known_ids:
                    known_urls.add(item["source_url"])
                    known_ids.add(item["doc_id"])
                    items.append(item)

        if db_category == "bare_acts" or normalized_category in {"bare_acts", *_ACT_SHORTCUTS}:
            client = get_ecourts_client(request)
            if client.config.is_available:
                try:
                    acts_res = await client.search_legislation_raw(query=live_query)
                    hits = (acts_res.get("data") or {}).get("hits") or []
                    for hit in hits[: max(0, limit - len(items))]:
                        key, num = hit.get("key"), hit.get("number")
                        if not key or not num:
                            continue
                        doc_id = f"ecourts:act:{key}:{num}"
                        if doc_id in known_ids:
                            continue
                        known_ids.add(doc_id)
                        items.append({
                            "doc_id": doc_id,
                            "title": f"{hit.get('title', 'Act')} — Section {num}: {hit.get('heading', '')}".strip(": "),
                            "category": normalized_category or "bare_acts",
                            "sub_category": "central",
                            "court_or_authority": "India Code / eCourts Legislation",
                            "citation_or_number": f"Act {key}, Section {num}",
                            "neutral_citation": f"Act {key}, Section {num}",
                            "publication_date": str(key).split("/")[0] if "/" in str(key) else None,
                            "source_url": clean_official_reference_url(hit.get("official_reference_url") or hit.get("url")),
                            "copyright_license": "India Code via eCourtsIndia partner; see provider terms",
                            "verification_status": "VERIFIED_AUTHORIZED",
                            "completeness_status": "METADATA_ONLY",
                            "source_classification": "AUTHORIZED_REPOSITORY",
                            "retrieval_status": "DISCOVERED",
                            "availability_message": "Statutory section discovered via India Code / eCourts; click Read Original Document to load full section text.",
                            "has_readable_document": True,
                            "has_original_file": False,
                            "excerpt": f"Section {num} — {hit.get('heading', '')}".strip(" —"),
                            "full_text": None,
                            "metadata": {"source_provider": "ecourts_acts", "act_key": str(key), "section_number": str(num)},
                        })
                except Exception as exc:
                    logger.warning("Live eCourts legislation search failed: %s", exc)
                    warnings.append("India Code/eCourts legislation could not be reached.")

        if normalized_category in {"", "all", "supreme_court", "high_courts", "judgments", "case_citations", "related_cases"} and len(items) < 5:
            ec_court = court or ("Supreme Court" if normalized_category == "supreme_court" else ("High Court" if normalized_category == "high_courts" else None))
            ec_items, _, ec_warn = await _search_ecourts_live(
                request, live_query, ec_court, max(4, limit - len(items)), 0,
                db=db, category=normalized_category or "judgments", resolve_top=True,
            )
            warnings.extend(ec_warn)
            for item in ec_items:
                if item["doc_id"] not in known_ids:
                    known_ids.add(item["doc_id"])
                    items.append(item)

        if len(items) < 5 and source_id == "all":
            try:
                web_items = await _enrich_from_web(
                    db,
                    query=live_query,
                    category=normalized_category or "judgments",
                    limit=max(4, limit - len(items)),
                )
                for item in web_items:
                    if item.get("source_url") not in known_urls and item["doc_id"] not in known_ids:
                        known_urls.add(item.get("source_url"))
                        known_ids.add(item["doc_id"])
                        items.append(item)
            except Exception as exc:
                logger.warning("Live catalog web enrichment skipped: %s", exc)

    effective_total = max(total, len(items))
    return {"total": effective_total, "items": items[:limit], "warnings": warnings}


@router.get("/ecourts/case/{cnr}")
async def get_ecourts_case_detail(
    cnr: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Fetch full live eCourts case details and actual order PDF/markdown for in-app reading."""
    client = get_ecourts_client(request)
    if not client.config.is_available:
        raise HTTPException(status_code=503, detail="Live eCourts provider is unavailable.")
    from backend.services.document_resolution import DocumentResolutionService

    resolver = DocumentResolutionService()
    resolved = await resolver.resolve_ecourts_case(client, cnr)
    if resolved.retrieval_status in {"VERIFIED", "PARTIALLY_EXTRACTED"}:
        await resolver.persist_document(db, resolved)
    has_readable = bool(resolved.full_text.strip()) or bool(resolved.storage_path)
    return {
        "doc_id": resolved.doc_id,
        "title": resolved.title,
        "category": "court_orders",
        "sub_category": "court_order",
        "court_or_authority": resolved.court or "eCourts Partner Record",
        "citation_or_number": resolved.case_number or resolved.citation or cnr,
        "neutral_citation": cnr,
        "publication_date": resolved.judgment_date,
        "source_url": resolved.original_url,
        "verification_status": "VERIFIED_AUTHORIZED",
        "completeness_status": (
            "COMPLETE_FULL_TEXT"
            if resolved.retrieval_status == "VERIFIED"
            else ("PARTIAL_TEXT" if has_readable else "METADATA_ONLY")
        ),
        "source_classification": resolved.source_classification,
        "retrieval_status": resolved.retrieval_status,
        "availability_message": resolved.availability_message,
        "has_readable_document": has_readable,
        "has_original_file": bool(resolved.storage_path),
        "mime_type": resolved.mime_type,
        "page_count": resolved.page_count,
        "excerpt": (resolved.full_text or resolved.availability_message)[:360],
        "full_text": resolved.full_text or None,
        "processing_errors": resolved.processing_errors,
        "metadata": {
            "source_provider": "ecourts",
            "cnr": cnr,
            "case_number": resolved.case_number,
            "decision_date": resolved.judgment_date,
            "judges": resolved.bench,
            "acts_referenced": resolved.provisions,
            "content_mode": "FULL_TEXT" if resolved.full_text else "METADATA_ONLY",
        },
    }


@router.get("/ecourts/act/{key:path}/section/{number}")
async def get_ecourts_act_section_detail(
    key: str,
    number: str,
    request: Request,
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Fetch full statutory section text from eCourts Legislation API for in-app reading."""
    client = get_ecourts_client(request)
    if not client.config.is_available:
        raise HTTPException(status_code=503, detail="Live eCourts provider is unavailable.")
    try:
        raw = await client.get_act_section(key, number)
        data = raw.get("data") or {}
        act = data.get("act") or {}
        sec = data.get("section") or {}
        act_title = act.get("title") or f"Act {key}"
        heading = sec.get("heading") or ""
        text = sec.get("text") or ""
        full_text = f"{act_title}\nSection {sec.get('number', number)}: {heading}\n\n{text}".strip()
        return {
            "doc_id": f"ecourts:act:{key}:{number}",
            "title": f"{act_title} — Section {number}: {heading}".strip(": "),
            "citation_or_number": f"Act {key}, Section {number}",
            "source_url": clean_official_reference_url(sec.get("official_reference_url") or sec.get("url")),
            "full_text": full_text,
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not fetch section {number} of {key}: {exc}") from exc


_TEMPLATES_PATH = Path(__file__).resolve().parents[1] / "data" / "indian_legal_draft_templates.json"


@lru_cache(maxsize=1)
def _load_indian_draft_templates() -> List[Dict[str, Any]]:
    if not _TEMPLATES_PATH.exists():
        return []
    raw = json.loads(_TEMPLATES_PATH.read_text(encoding="utf-8"))
    return [
        {
            "doc_id": item["id"],
            "title": item["title"],
            "category": "draft_templates",
            "sub_category": item.get("category"),
            "court_or_authority": "AdvocatePlace Indian Legal Drafts",
            "citation_or_number": item.get("case_type"),
            "neutral_citation": None,
            "publication_date": None,
            "source_url": item.get("source_url"),
            "copyright_license": "AdvocatePlace Template",
            "verification_status": "VERIFIED",
            "completeness_status": "COMPLETE_FULL_TEXT",
            "excerpt": item.get("summary", ""),
            "full_text": item.get("content", ""),
            "metadata": {
                "content_mode": "FULL_TEXT",
                "case_type": item.get("case_type"),
                "template_category": item.get("category"),
            },
        }
        for item in raw
    ]


@router.get("/templates")
async def list_indian_draft_templates(
    q: Optional[str] = Query(None, description="Search templates by title, category, or text"),
    category: Optional[str] = Query(None, description="Filter by template category"),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    items = _load_indian_draft_templates()
    if category and category.lower() not in {"all", "draft_templates"}:
        cat_l = category.strip().lower()
        items = [i for i in items if (i.get("sub_category") or "").lower() == cat_l]
    if q and q.strip():
        needle = q.strip().lower()
        items = [
            i
            for i in items
            if needle in (i.get("title") or "").lower()
            or needle in (i.get("sub_category") or "").lower()
            or needle in (i.get("citation_or_number") or "").lower()
            or needle in (i.get("full_text") or "").lower()
        ]
    return {"total": len(items), "items": items}
