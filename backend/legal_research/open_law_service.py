from __future__ import annotations

from datetime import datetime, timezone
import logging
import re
from typing import Any, Optional

from sqlalchemy import and_, case, false, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models.library_catalog import LibraryCatalogDocument
from backend.knowledge_graph.datasets.open_india_law_loader import (
    CC_BY_4_ATTRIBUTION,
    OpenIndiaLawLoader,
    RawLegalRecord,
)
from backend.legal_research.ingestion_service import (
    CompletenessStatus,
    VerificationStatus,
    content_ingestion_pipeline,
)
from backend.web_research.security import clean_official_reference_url

logger = logging.getLogger(__name__)
VERIFIED_STATUSES = (
    VerificationStatus.VERIFIED_OFFICIAL,
    VerificationStatus.VERIFIED_AUTHORIZED,
)

def resolve_official_source_url(
    category: str,
    court: Optional[str],
    source_url: Optional[str],
    pdf_url: Optional[str],
) -> Optional[str]:
    """Return only a document-specific official source URL."""
    for candidate in (source_url, pdf_url):
        if not candidate:
            continue
        cleaned = clean_official_reference_url(candidate)
        if cleaned:
            return cleaned
        if content_ingestion_pipeline.assess_source_verification(candidate) in VERIFIED_STATUSES:
            return candidate.strip()
    return None


def _map_record_to_catalog_payload(record: RawLegalRecord) -> dict[str, Any]:
    """Convert a normalized RawLegalRecord into a LibraryCatalogDocument row dict."""
    if record.source_type == "STATUTE":
        category = "bare_acts"
        sub_category = (record.jurisdiction or "central").lower()
    elif record.source_type == "REGULATION":
        category = "regulations"
        sub_category = (record.jurisdiction or "regulator").lower()
    elif record.source_type == "TRIBUNAL":
        category = "tribunals"
        sub_category = str(record.metadata.get("forum") or "tribunal").lower()
    else:
        court_type = str(record.metadata.get("court_type") or "").lower()
        is_sc = court_type == "supreme_court" or (
            record.court is not None and "supreme court" in record.court.lower()
        )
        category = "supreme_court" if is_sc else "high_courts"
        sub_category = record.court or category

    text = (record.text or "").strip()
    if not text:
        completeness = CompletenessStatus.METADATA_ONLY
    elif len(text) > 1200 or record.source_type in {"STATUTE", "REGULATION"}:
        completeness = CompletenessStatus.COMPLETE_FULL_TEXT
    else:
        completeness = CompletenessStatus.PARTIAL_TEXT

    source_url = resolve_official_source_url(
        category, record.court, record.source_url, record.pdf_url
    )
    verification = content_ingestion_pipeline.assess_source_verification(source_url)
    content_hash = content_ingestion_pipeline.compute_content_hash(
        text or record.title_en
    )

    return {
        "doc_id": record.doc_id,
        "title": record.title_en[:500],
        "category": category,
        "sub_category": sub_category[:150] if sub_category else None,
        "court_or_authority": (
            record.court
            or ("Parliament of India" if sub_category == "central" else record.jurisdiction)
        ),
        "citation_or_number": record.citation[:255] if record.citation else None,
        "publication_date": str(record.year) if record.year else None,
        "author_publisher": record.source_publisher or "Open India Law (India Code)",
        "source_url": source_url[:1000] if source_url else None,
        "source_identifier": f"open_india_law:{record.doc_id}"[:255],
        "language": str(record.metadata.get("language") or "en")[:20],
        "edition_version": "vaquill/open-india-law",
        "copyright_license": "CC-BY-4.0",
        "verification_status": verification,
        "completeness_status": completeness,
        "content_hash": content_hash,
        "metadata_json": {
            "license": "CC-BY-4.0",
            "attribution": CC_BY_4_ATTRIBUTION,
            "content_mode": record.content_mode,
            "act_id": record.act_id,
            "chapter": record.chapter,
            "section_number": record.section_number,
            "section_title": record.section_title,
            "judges": record.judges,
            "acts_referenced": record.acts_referenced,
            "cases_cited": record.cases_cited,
            "pdf_url": record.pdf_url,
            "mirror_url": record.mirror_url,
            "section_type": record.metadata.get("section_type"),
            "section_priority": record.metadata.get("section_priority"),
            "forum": record.metadata.get("forum"),
            "bench": record.metadata.get("bench"),
            "case_number": record.metadata.get("case_number"),
            "decision_date": record.metadata.get("decision_date"),
            "case_id": record.metadata.get("case_id"),
            "chunk_id": record.metadata.get("chunk_id"),
            "court_type": record.metadata.get("court_type"),
            "section_type": record.metadata.get("section_type"),
            "section_priority": record.metadata.get("section_priority"),
        },
        "full_text": text or None,
    }


async def upsert_open_law_record(
    session: AsyncSession,
    record: RawLegalRecord,
) -> LibraryCatalogDocument:
    """Idempotently insert or update a single RawLegalRecord in library_catalog_documents."""
    payload = _map_record_to_catalog_payload(record)
    stmt = select(LibraryCatalogDocument).where(
        or_(
            LibraryCatalogDocument.doc_id == payload["doc_id"],
            LibraryCatalogDocument.source_identifier == payload["source_identifier"],
        )
    )
    existing = (await session.execute(stmt)).scalar_one_or_none()
    if existing is not None:
        for key, value in payload.items():
            if key != "id":
                setattr(existing, key, value)
        existing.last_verified_at = datetime.now(timezone.utc)
        await session.flush()
        return existing

    doc = LibraryCatalogDocument(**payload)
    session.add(doc)
    await session.flush()
    return doc


async def ingest_open_law_provision(
    session: AsyncSession,
    provision_data: dict[str, Any],
    part_index: int = 0,
    is_regulation: bool = False,
) -> LibraryCatalogDocument:
    """Ingest a Central/State statutory provision or regulator rule."""
    loader = OpenIndiaLawLoader()
    record = loader.parse_legislation_record(
        provision_data, part_index=part_index, is_regulation=is_regulation
    )
    return await upsert_open_law_record(session, record)


async def ingest_open_law_judgment(
    session: AsyncSession,
    judgment_data: dict[str, Any],
) -> LibraryCatalogDocument:
    """Ingest a Supreme Court or High Court judgment chunk."""
    loader = OpenIndiaLawLoader()
    record = loader.parse_judgment_chunk(judgment_data)
    return await upsert_open_law_record(session, record)


async def ingest_open_law_tribunal_record(
    session: AsyncSession,
    tribunal_data: dict[str, Any],
) -> LibraryCatalogDocument:
    """Ingest a tribunal or regulatory body case record (metadata + official PDF URL)."""
    loader = OpenIndiaLawLoader()
    record = loader.parse_tribunal_record(tribunal_data)
    return await upsert_open_law_record(session, record)


async def ingest_open_law_records_batch(
    session: AsyncSession,
    records: list[RawLegalRecord],
) -> dict[str, int]:
    """Batch-upsert RawLegalRecords with per-batch deduplication."""
    seen: set[str] = set()
    upserted = 0
    skipped = 0
    for rec in records:
        if rec.doc_id in seen:
            skipped += 1
            continue
        seen.add(rec.doc_id)
        await upsert_open_law_record(session, rec)
        upserted += 1
    await session.commit()
    return {"upserted": upserted, "duplicates_skipped": skipped}


async def search_open_law_catalog(
    session: AsyncSession,
    query: str,
    *,
    category: Optional[str] = None,
    court: Optional[str] = None,
    year: Optional[int] = None,
    limit: int = 20,
    offset: int = 0,
) -> list[LibraryCatalogDocument]:
    """Search Open India Law items stored in library_catalog_documents."""
    rows, _ = await search_verified_catalog(
        session,
        query,
        category=category,
        court=court,
        year=year,
        limit=limit,
        offset=offset,
        source_prefix="open_india_law:",
    )
    return rows


async def search_verified_catalog(
    session: AsyncSession,
    query: Optional[str] = None,
    *,
    categories: Optional[list[str]] = None,
    category: Optional[str] = None,
    sub_category: Optional[str] = None,
    court: Optional[str] = None,
    year: Optional[int] = None,
    act_id: Optional[str] = None,
    verification_status: Optional[str] = None,
    source_prefix: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[LibraryCatalogDocument], int]:
    """Search sourced catalog records; never expose unverified or sourceless entries."""
    stmt = select(LibraryCatalogDocument).where(
        LibraryCatalogDocument.verification_status.in_(VERIFIED_STATUSES),
        LibraryCatalogDocument.source_url.is_not(None),
        # These legacy identifiers do not name a verifiable source provider.
        LibraryCatalogDocument.source_identifier.not_like("ebook:%"),
        LibraryCatalogDocument.source_identifier.not_like("src_%"),
    )

    if source_prefix:
        stmt = stmt.where(
            LibraryCatalogDocument.source_identifier.like(f"{source_prefix}%")
        )

    cleaned_query = (query or "").strip()
    terms: list[str] = []
    if cleaned_query:
        terms = re.findall(r"[\w]+", cleaned_query, flags=re.UNICODE)
        if not terms:
            stmt = stmt.where(false())
        searchable_fields = (
            LibraryCatalogDocument.title,
            LibraryCatalogDocument.citation_or_number,
            LibraryCatalogDocument.full_text,
        )
        if terms:
            stmt = stmt.where(and_(
                *(
                    or_(*(field.ilike(f"%{term}%", escape="\\") for field in searchable_fields))
                    for term in terms[:12]
                )
            ))

    if category:
        stmt = stmt.where(LibraryCatalogDocument.category == category.strip().lower())
    if sub_category:
        stmt = stmt.where(
            LibraryCatalogDocument.sub_category.ilike(sub_category.strip())
        )
    if categories:
        stmt = stmt.where(
            LibraryCatalogDocument.category.in_(
                [item.strip().lower() for item in categories]
            )
        )
    if court:
        stmt = stmt.where(
            LibraryCatalogDocument.court_or_authority.ilike(f"%{court.strip()}%")
        )
    if year is not None:
        stmt = stmt.where(LibraryCatalogDocument.publication_date == str(year))
    if act_id:
        stmt = stmt.where(LibraryCatalogDocument.metadata_json["act_id"].as_string() == act_id)
    if verification_status:
        stmt = stmt.where(
            LibraryCatalogDocument.verification_status
            == verification_status.strip().upper()
        )

    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = int((await session.execute(count_stmt)).scalar_one() or 0)
    ordering = [LibraryCatalogDocument.updated_at.desc()]
    if terms:
        title_match = and_(*(LibraryCatalogDocument.title.ilike(f"%{term}%") for term in terms[:12]))
        citation_match = and_(*(LibraryCatalogDocument.citation_or_number.ilike(f"%{term}%") for term in terms[:12]))
        ordering.insert(0, case((title_match, 0), (citation_match, 1), else_=2))
    stmt = (
        stmt.order_by(*ordering)
        .limit(max(1, min(limit, 500)))
        .offset(max(0, offset))
    )
    result = await session.execute(stmt)
    return list(result.scalars().all()), total


async def count_open_law_catalog(
    session: AsyncSession,
    *,
    category: Optional[str] = None,
) -> int:
    stmt = select(func.count(LibraryCatalogDocument.id)).where(
        LibraryCatalogDocument.source_identifier.like("open_india_law:%"),
        LibraryCatalogDocument.verification_status.in_(VERIFIED_STATUSES),
        LibraryCatalogDocument.source_url.is_not(None),
    )
    if category:
        stmt = stmt.where(LibraryCatalogDocument.category == category.strip().lower())
    result = await session.execute(stmt)
    return int(result.scalar_one() or 0)









