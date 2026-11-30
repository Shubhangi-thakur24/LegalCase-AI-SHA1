"""Advanced case-law discovery over sourced catalog judgments."""

from __future__ import annotations

import math
import re
from typing import Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from backend.legal_research.open_law_service import search_verified_catalog
from backend.schemas.case_law import (
    CaseLawRecord,
    CaseLawSearchRequest,
    CaseLawSearchResponse,
)
from backend.web_research.security import clean_official_reference_url


def _clean(val: Optional[str]) -> str:
    return (val or "").strip().lower()


def _extract_year(date_str: Optional[str]) -> Optional[int]:
    if not date_str:
        return None
    match = re.search(r"\b(19\d{2}|20\d{2})\b", str(date_str))
    return int(match.group(1)) if match else None


def _extract_parties(title: str) -> tuple[str, str]:
    """Parse 'Petitioner v. Respondent' into distinct party names."""
    parts = re.split(r"\s+(?:v\.|vs\.|versus)\s+", title, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    return title.strip(), ""


def _calculate_relevance(record: dict[str, Any], req: CaseLawSearchRequest) -> tuple[float, list[str]]:
    """Compute an explainable, deterministic relevance ranking score from 0.0 to 1.0."""
    score = 0.40  # base relevance floor
    matched_reasons: list[str] = []

    q = _clean(req.query or req.keywords)
    case_name = _clean(req.case_name)
    citation = _clean(req.citation)
    court = _clean(req.court)
    judge = _clean(req.judge)
    provision = _clean(req.legal_provision)
    parties = _clean(req.parties)
    subject = _clean(req.subject)

    rec_title = _clean(record.get("title"))
    rec_cite = _clean(record.get("citation"))
    rec_court = _clean(record.get("court"))
    rec_judge = _clean(record.get("judge"))
    rec_parties = _clean(record.get("parties"))
    rec_subject = _clean(record.get("subject"))
    rec_ratio = _clean(record.get("ratio") or record.get("excerpt"))
    rec_provisions = [_clean(p) for p in record.get("legal_provisions", [])]

    # Citation exact or partial boost (+0.40)
    if citation:
        if citation == rec_cite:
            score += 0.40
            matched_reasons.append(f"Exact citation match for '{req.citation}'")
        elif citation in rec_cite or rec_cite in citation:
            score += 0.30
            matched_reasons.append(f"Partial citation match for '{req.citation}'")
    elif q and q in rec_cite:
        score += 0.35
        matched_reasons.append(f"Citation match in query: {rec_cite}")

    # Case name / Title boost (+0.35)
    if case_name:
        if case_name in rec_title:
            score += 0.35
            matched_reasons.append(f"Case name match for '{req.case_name}'")
        else:
            words = [w for w in case_name.split() if len(w) > 3]
            if any(w in rec_title for w in words):
                score += 0.20
                matched_reasons.append("Partial case title match")
    elif q and any(w in rec_title for w in q.split() if len(w) > 3):
        score += 0.25
        matched_reasons.append("Title keywords matched")

    # Legal provision boost (+0.25)
    if provision:
        if any(provision in p or p in provision for p in rec_provisions) or provision in rec_ratio:
            score += 0.25
            matched_reasons.append(f"Statutory provision match for '{req.legal_provision}'")
    elif q and any(q in p for p in rec_provisions):
        score += 0.20
        matched_reasons.append("Provision referenced in query")

    # Court filter boost (+0.15)
    if court:
        if court in rec_court or rec_court in court:
            score += 0.15
            matched_reasons.append(f"Court matched: {record.get('court')}")
        else:
            return 0.0, []  # hard filter exclusion

    # Judge filter boost (+0.15)
    if judge:
        if judge in rec_judge or judge in rec_ratio:
            score += 0.15
            matched_reasons.append(f"Judge / Bench matched: {record.get('judge')}")
        else:
            return 0.0, []  # hard filter exclusion

    # Parties filter boost (+0.15)
    if parties:
        if parties in rec_parties or parties in rec_title:
            score += 0.15
            matched_reasons.append("Parties matched")
        else:
            words = [w for w in parties.split() if len(w) > 3]
            if any(w in rec_parties for w in words):
                score += 0.10
                matched_reasons.append("Party name matched")
            else:
                return 0.0, []

    # Subject filter boost (+0.15)
    if subject:
        if subject in rec_subject or subject in rec_ratio:
            score += 0.15
            matched_reasons.append(f"Subject category matched: {record.get('subject')}")
        else:
            return 0.0, []

    # Year & Date filtering
    rec_year = record.get("year")
    if req.year is not None and rec_year != req.year:
        return 0.0, []
    if req.date_from:
        y_from = _extract_year(req.date_from)
        if y_from and rec_year and rec_year < y_from:
            return 0.0, []
    if req.date_to:
        y_to = _extract_year(req.date_to)
        if y_to and rec_year and rec_year > y_to:
            return 0.0, []

    # General keywords matching in ratio / holding
    if q:
        kw_tokens = [tok for tok in q.split() if len(tok) > 3]
        matched_kw = sum(1 for tok in kw_tokens if tok in rec_ratio or tok in rec_title)
        if matched_kw > 0:
            score += min(0.25, matched_kw * 0.08)
            matched_reasons.append(f"{matched_kw} keyword matches in legal holding")

    final_score = min(0.99, max(0.40, score))
    return round(final_score, 2), matched_reasons


async def search_case_law(
    req: CaseLawSearchRequest,
    db: Optional[AsyncSession] = None,
    user_id: Optional[str] = None,
) -> CaseLawSearchResponse:
    """Search only verified case-law records; chamber matters are never mixed into public law."""
    warnings: list[str] = []
    corpus: list[dict[str, Any]] = []
    catalog_total = 0
    if db is not None:
        search_text = (
            req.query or req.case_name or req.citation
            or req.legal_provision or req.keywords
        )
        records, catalog_total = await search_verified_catalog(
            db,
            search_text,
            categories=["supreme_court", "high_courts"],
            court=req.court,
            year=req.year,
            limit=500,
        )
        for item in records:
            metadata = item.metadata_json or {}
            title = item.title
            petitioner, respondent = _extract_parties(title)
            judges = metadata.get("judges") or []
            provisions = metadata.get("acts_referenced") or []
            excerpt = (item.full_text or "")[:2000]
            corpus.append({
                "id": item.doc_id,
                "source_id": "verified_library_catalog",
                "source_document_id": item.doc_id,
                "title": title,
                "citation": item.citation_or_number,
                "court": item.court_or_authority,
                "judge": ", ".join(judges) if isinstance(judges, list) else str(judges),
                "date": item.publication_date,
                "year": _extract_year(item.publication_date),
                "legal_provisions": provisions if isinstance(provisions, list) else [],
                "parties": f"{petitioner} v. {respondent}" if respondent else title,
                "subject": item.category,
                "ratio": None,
                "excerpt": excerpt,
                "legal_status": "UNSPECIFIED",
                "source_url": clean_official_reference_url(item.source_url),
                "source": item.court_or_authority or item.category,
                "permits_import": "CC-BY" in (item.copyright_license or "").upper(),
            })
        if catalog_total > len(records):
            warnings.append(
                "Search is limited to the first 500 verified catalog records; refine the query for more targeted results."
            )
    else:
        warnings.append("Verified legal catalog is unavailable for this search.")

    # Calculate relevance and apply filters
    scored_records: list[tuple[float, dict[str, Any]]] = []
    has_active_query = any([
        req.query, req.case_name, req.citation, req.court, req.judge,
        req.date_from, req.date_to, req.year, req.legal_provision,
        req.parties, req.subject, req.keywords,
    ])

    for item in corpus:
        if has_active_query:
            score, reasons = _calculate_relevance(item, req)
            if score > 0.0:
                scored_records.append((score, item))
        else:
            # Default browse view: landmark/reported baseline
            scored_records.append((0.75, item))

    # Apply sorting
    sort_by = (req.sort_by or "relevance").lower()
    if sort_by == "date_desc":
        scored_records.sort(key=lambda x: (x[1].get("year") or 0, x[0]), reverse=True)
    elif sort_by == "date_asc":
        scored_records.sort(key=lambda x: (x[1].get("year") or 9999, -x[0]))
    elif sort_by == "title_asc":
        scored_records.sort(key=lambda x: x[1].get("title", "").lower())
    else:  # "relevance"
        scored_records.sort(key=lambda x: x[0], reverse=True)

    total_results = len(scored_records)
    total_pages = max(1, math.ceil(total_results / req.page_size))
    offset = (req.page - 1) * req.page_size
    paged = scored_records[offset : offset + req.page_size]

    results: list[CaseLawRecord] = []
    for score, rec in paged:
        results.append(
            CaseLawRecord(
                id=rec["id"],
                source_id=rec["source_id"],
                source_document_id=rec["source_document_id"],
                title=rec["title"],
                citation=rec.get("citation"),
                court=rec.get("court"),
                judge=rec.get("judge"),
                date=rec.get("date"),
                year=rec.get("year"),
                legal_provisions=rec.get("legal_provisions") or [],
                parties=rec.get("parties"),
                subject=rec.get("subject"),
                ratio=rec.get("ratio"),
                excerpt=rec.get("excerpt"),
                legal_status=rec.get("legal_status", "UPHELD"),
                score=score,
                source_url=rec.get("source_url"),
                source=rec.get("source", "Supreme Court of India"),
                permits_import=rec.get("permits_import", True),
            )
        )

    applied_filters = {
        k: v for k, v in {
            "case_name": req.case_name,
            "citation": req.citation,
            "court": req.court,
            "judge": req.judge,
            "year": req.year,
            "date_from": req.date_from,
            "date_to": req.date_to,
            "legal_provision": req.legal_provision,
            "parties": req.parties,
            "subject": req.subject,
            "keywords": req.keywords,
        }.items() if v is not None and str(v).strip()
    }

    return CaseLawSearchResponse(
        query=req.query or req.case_name or req.citation or "All Judgments",
        page=req.page,
        page_size=req.page_size,
        total_results=total_results,
        total_pages=total_pages,
        has_more=req.page < total_pages,
        results=results,
        applied_filters=applied_filters,
        sort_by=sort_by,
        warnings=warnings,
    )
