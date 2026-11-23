from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any, Optional

from sqlalchemy import func, or_, select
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

logger = logging.getLogger(__name__)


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

    source_url = record.source_url or record.pdf_url
    verification = (
        VerificationStatus.VERIFIED_OFFICIAL
        if source_url
        else VerificationStatus.VERIFIED_AUTHORIZED
    )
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
    stmt = select(LibraryCatalogDocument).where(
        LibraryCatalogDocument.source_identifier.like("open_india_law:%")
    )

    cleaned_query = (query or "").strip()
    if cleaned_query:
        pattern = f"%{cleaned_query}%"
        stmt = stmt.where(
            or_(
                LibraryCatalogDocument.title.ilike(pattern),
                LibraryCatalogDocument.citation_or_number.ilike(pattern),
                LibraryCatalogDocument.full_text.ilike(pattern),
            )
        )

    if category:
        stmt = stmt.where(LibraryCatalogDocument.category == category.strip().lower())
    if court:
        stmt = stmt.where(
            LibraryCatalogDocument.court_or_authority.ilike(f"%{court.strip()}%")
        )
    if year is not None:
        stmt = stmt.where(LibraryCatalogDocument.publication_date == str(year))

    stmt = (
        stmt.order_by(LibraryCatalogDocument.updated_at.desc())
        .limit(max(1, min(limit, 100)))
        .offset(max(0, offset))
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def count_open_law_catalog(
    session: AsyncSession,
    *,
    category: Optional[str] = None,
) -> int:
    stmt = select(func.count(LibraryCatalogDocument.id)).where(
        LibraryCatalogDocument.source_identifier.like("open_india_law:%")
    )
    if category:
        stmt = stmt.where(LibraryCatalogDocument.category == category.strip().lower())
    result = await session.execute(stmt)
    return int(result.scalar_one() or 0)