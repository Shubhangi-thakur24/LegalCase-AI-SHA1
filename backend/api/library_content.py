"""API endpoints for verified legal content stored in the library catalog."""

from __future__ import annotations

from functools import lru_cache
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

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
        "excerpt": (record.full_text or "")[:360],
        "full_text": record.full_text,
        "metadata": record.metadata_json or {},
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


def _ecourts_case_item(case: Any) -> Dict[str, Any]:
    title_parts = [p for p in [" vs ".join(filter(None, [", ".join(case.petitioners[:2]), ", ".join(case.respondents[:2])])), case.registration_number or case.case_type] if p]
    title = " — ".join(title_parts) if title_parts else (case.cnr or "Court Case Record")
    raw = case.raw_source or {}
    documents = raw.get("files") or raw.get("documents") or raw.get("judgmentOrders") or []
    body = "\n\n".join(
        str(file.get("markdownContent")).strip()
        for file in documents
        if isinstance(file, dict) and str(file.get("markdownContent") or "").strip()
    )
    return {
        "doc_id": f"ecourts:case:{case.cnr or case.id}",
        "title": title[:500],
        "category": "ecourts",
        "sub_category": case.case_type or "court_case",
        "court_or_authority": case.court_name or "eCourts India",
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
        "excerpt": body[:360],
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
        },
    }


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
) -> tuple[list[Dict[str, Any]], int, list[str]]:
    client = get_ecourts_client(request)
    if not client.config.is_available:
        return [], 0, ["The eCourts live source is not configured."]
    effective_query = " ".join(part for part in [(query or "").strip(), (court or "").strip()] if part) or "court"
    page_size = max(1, min(limit, client.config.max_page_size, 20))
    page_number = (offset // page_size) + 1
    try:
        res = await client.search_cases(query=effective_query, page_size=page_size, page_number=page_number)
        return [_ecourts_case_item(c) for c in res.cases], int(res.total_results or len(res.cases)), []
    except Exception as exc:
        logger.warning("Live eCourts library search failed: %s", exc)
        return [], 0, ["The eCourts live search failed. Try again later."]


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
    search_term = q if q is not None else query
    normalized_category = {
        "high_court": "high_courts",
        "statutes": "bare_acts",
        "laws": "bare_acts",
        "ebooks": "law_books",
        "research": "scholarly",
    }.get((category or "").strip().lower(), (category or "").strip().lower())

    if source_id == "ijfmr":
        normalized_category = "scholarly"
    elif source_id == "ecourtsindia":
        normalized_category = "ecourts"

    if normalized_category == "ecourts":
        if source_id == "open_india_law":
            return {"total": 0, "items": [], "warnings": []}
        items, total, warnings = await _search_ecourts_live(request, search_term, court, limit, offset)
        return {"total": total, "items": items, "warnings": warnings}

    categories_filter = ["law_books", "commentaries", "legal_history"] if normalized_category == "law_books" else None
    if source_id == "ijfmr":
        records, total = [], 0
    else:
        records, total = await search_verified_catalog(
            db,
            search_term,
            categories=categories_filter,
            category=None if categories_filter else (normalized_category or None),
            sub_category=subject,
            court=court,
            year=year,
            source_prefix="open_india_law:" if source_id == "open_india_law" else None,
            limit=limit,
            offset=offset,
        )
    items = [_catalog_item(record) for record in records]
    warnings: list[str] = []

    if normalized_category == "scholarly" and (search_term or "").strip() and source_id == "ijfmr":
        live_items, warnings = await _search_scholarly_live(search_term or "", subject, limit)
        known_urls = {item.get("source_url") for item in items}
        items.extend(item for item in live_items if item["source_url"] not in known_urls)

    # Enrich Bare Acts searches with live eCourts legislation if local matches are sparse
    if normalized_category == "bare_acts" and (search_term or "").strip() and len(items) < 5:
        client = get_ecourts_client(request)
        if client.config.is_available:
            try:
                acts_res = await client.search_legislation_raw(query=search_term.strip())
                hits = (acts_res.get("data") or {}).get("hits") or []
                for hit in hits[: max(0, limit - len(items))]:
                    key, num = hit.get("key"), hit.get("number")
                    if not key or not num:
                        continue
                    items.append({
                        "doc_id": f"ecourts:act:{key}:{num}",
                        "title": f"{hit.get('title', 'Act')} — Section {num}: {hit.get('heading', '')}".strip(": "),
                        "category": "bare_acts",
                        "sub_category": "central",
                        "court_or_authority": "India Code / eCourts Legislation",
                        "citation_or_number": f"Act {key}, Section {num}",
                        "neutral_citation": f"Act {key}, Section {num}",
                        "publication_date": str(key).split("/")[0] if "/" in str(key) else None,
                        "source_url": clean_official_reference_url(hit.get("official_reference_url") or hit.get("url")),
                        "copyright_license": "India Code via eCourtsIndia partner; see provider terms",
                        "verification_status": "VERIFIED_AUTHORIZED",
                        "completeness_status": "METADATA_ONLY",
                        "excerpt": "",
                        "full_text": None,
                        "metadata": {
                            "source_provider": "ecourts_acts",
                            "act_key": str(key),
                            "section_number": str(num),
                            "content_mode": "METADATA_ONLY",
                        },
                    })
                total = max(total, len(items))
            except Exception as exc:
                logger.warning("Live eCourts legislation search failed: %s", exc)
                warnings.append("India Code/eCourts legislation could not be reached.")
        else:
            warnings.append("India Code/eCourts legislation search is not configured.")

    return {"total": total + max(0, len(items) - len(records)), "items": items, "warnings": warnings}


@router.get("/ecourts/case/{cnr}")
async def get_ecourts_case_detail(
    cnr: str,
    request: Request,
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Fetch full live eCourts case details for in-app reading."""
    client = get_ecourts_client(request)
    if not client.config.is_available:
        raise HTTPException(status_code=503, detail="Live eCourts provider is unavailable.")
    try:
        raw = await client.get_case(cnr)
        payload_data = raw.get("data") if isinstance(raw.get("data"), dict) else raw
        case_data = payload_data.get("courtCaseData") if isinstance(payload_data.get("courtCaseData"), dict) else payload_data
        record = client.normalize_case(case_data)
        item = _ecourts_case_item(record)
        documents = payload_data.get("files") or payload_data.get("documents") or payload_data.get("judgmentOrders") or case_data.get("files") or case_data.get("judgmentOrders") or []
        item["full_text"] = "\n\n".join(
            str(doc.get("markdownContent")).strip()
            for doc in documents
            if isinstance(doc, dict) and str(doc.get("markdownContent") or "").strip()
        ) or None
        item["excerpt"] = (item["full_text"] or "")[:360]
        item["completeness_status"] = "COMPLETE_FULL_TEXT" if item["full_text"] else "METADATA_ONLY"
        item["metadata"]["content_mode"] = "FULL_TEXT" if item["full_text"] else "METADATA_ONLY"
        return item
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not fetch eCourts case {cnr}: {exc}") from exc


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
