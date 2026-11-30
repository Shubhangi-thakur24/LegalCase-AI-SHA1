import json
import logging
import re
from dataclasses import asdict
from html import escape
from html.parser import HTMLParser
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.database.models import Analysis, Document, User
from backend.database.session import get_db
from backend.knowledge_graph.nlp.citation_extractor import CitationExtractor
from backend.schemas.legal_editor import (
    CitationAuditReportResponse,
    CitationVerifyRequest,
    DraftSaveRequest,
    DraftExportRequest,
    DraftStreamRequest,
    DraftTransformRequest,
    ExportResponse,
    TransformResponse,
)
from backend.services.legal_drafting_factory import get_legal_drafting_agent

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/cases", tags=["Legal Editor"])
_DRAFT_ANALYSIS_TYPE = "legal_editor_draft"
_DRAFT_TAGS = {"b", "strong", "i", "em", "u", "h1", "h2", "ol", "ul", "li", "p", "div", "br"}


class _SafeDraftHTML(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _DRAFT_TAGS:
            self.parts.append(f"<{tag}>")

    def handle_endtag(self, tag: str) -> None:
        if tag in _DRAFT_TAGS and tag != "br":
            self.parts.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        self.parts.append(escape(data))


def _sanitize_draft_html(value: str | None) -> str | None:
    if value is None:
        return None
    parser = _SafeDraftHTML()
    parser.feed(value)
    parser.close()
    return "".join(parser.parts)


@router.get("/{case_id}/editor/draft")
async def load_draft(
    case_id: UUID,
    draft_type: str = Query("bail", pattern=r"^(bail|anticipatory_bail|quashing|appeal|writ|civil_suit|legal_notice|affidavit)$"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await get_authorized_case(case_id, user, db)
    row = await db.scalar(
        select(Analysis)
        .where(
            Analysis.case_id == case_id,
            Analysis.user_id == user.id,
            Analysis.analysis_type == _DRAFT_ANALYSIS_TYPE,
            Analysis.result["draft_type"].as_string() == draft_type,
        )
        .order_by(Analysis.updated_at.desc())
        .limit(1)
    )
    return row.result if row and row.result else {"draft_text": "", "draft_type": draft_type, "language": "en"}


@router.put("/{case_id}/editor/draft")
async def save_draft(
    case_id: UUID,
    payload: DraftSaveRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await get_authorized_case(case_id, user, db, allowed_roles={"EDITOR"})
    row = await db.scalar(
        select(Analysis)
        .where(
            Analysis.case_id == case_id,
            Analysis.user_id == user.id,
            Analysis.analysis_type == _DRAFT_ANALYSIS_TYPE,
            Analysis.result["draft_type"].as_string() == payload.draft_type,
        )
        .order_by(Analysis.updated_at.desc())
        .limit(1)
    )
    if row is None:
        row = Analysis(case_id=case_id, user_id=user.id, analysis_type=_DRAFT_ANALYSIS_TYPE)
        db.add(row)
    row.status = "SAVED"
    row.result = {**payload.model_dump(exclude_none=True), "draft_html": _sanitize_draft_html(payload.draft_html)}
    try:
        await db.commit()
    except Exception as exc:
        await db.rollback()
        logger.exception("Could not save legal editor draft for case %s", case_id)
        raise HTTPException(status_code=500, detail="Could not save this draft.") from exc
    return {"saved": True, "updated_at": row.updated_at}


async def _load_case_documents(db: AsyncSession, case_id: UUID) -> list[dict]:
    result = await db.scalars(
        select(Document)
        .where(Document.case_id == case_id)
        .order_by(Document.created_at.desc())
    )
    return [
        {
            "id": str(document.id),
            "filename": document.filename,
            "normalized_text": document.normalized_text or "",
        }
        for document in result.all()
    ]


@router.post("/{case_id}/editor/draft/stream")
async def stream_draft(
    case_id: UUID,
    payload: DraftStreamRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    case = await get_authorized_case(case_id, user, db)
    documents = await _load_case_documents(db, case.id)
    agent = await get_legal_drafting_agent(request)

    async def events():
        try:
            async for name, data in agent.stream_draft(
                case_id=str(case.id),
                case_title=case.title,
                user_query=payload.user_query,
                draft_type=payload.draft_type,
                case_documents=documents,
                language=payload.language,
                existing_draft=payload.existing_draft or "",
                current_section=payload.current_section or "",
            ):
                if await request.is_disconnected():
                    break
                yield f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"
        except Exception:
            logger.exception("Legal draft stream failed for case %s.", case_id)
            yield 'event: error\ndata: {"message":"Draft generation failed"}\n\n'

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _fallback_transform(text: str, transform_type: str, language: str = "en") -> str:
    cleaned = (text or "").strip()
    if not cleaned:
        return text

    if transform_type == "strengthen_with_precedent":
        note = (
            "[प्रामाणिक विधिक स्रोत उपलब्ध न होने के कारण कोई मिसाल नहीं जोड़ी गई; उद्धरणों की पुष्टि आवश्यक है.]"
            if language == "hi"
            else "[No precedent was added because authoritative source verification is unavailable.]"
        )
        return f"{cleaned}\n\n{note}"

    elif transform_type == "convert_to_grounds":
        lines = [line.strip() for line in cleaned.split("\n") if line.strip()]
        if not lines:
            lines = [cleaned]
        grounds = []
        for idx, line in enumerate(lines, start=1):
            line_clean = line.lstrip("0123456789.-) ")
            if language == "hi":
                grounds.append(f"{idx}. यह कि {line_clean}")
            else:
                grounds.append(f"{idx}. THAT {line_clean}")
        return "\n\n".join(grounds)

    elif transform_type == "translate_bilingual":
        en_to_hi = {
            "petition": "याचिका",
            "petitioner": "याचिकाकर्ता",
            "respondent": "प्रत्यर्थी",
            "ground": "आधार",
            "prayer": "प्रार्थना",
            "bail": "जमानत",
            "affidavit": "शपथ-पत्र",
            "quashing": "निरस्तीकरण",
            "court": "न्यायालय",
            "advocate": "अधिवक्ता",
        }
        hi_to_en = {v: k for k, v in en_to_hi.items()}
        res = cleaned
        if language == "hi":
            for en_word, hi_word in en_to_hi.items():
                res = re.sub(rf"\b{en_word}\b", hi_word, res, flags=re.IGNORECASE)
            return res
        else:
            for hi_word, en_word in hi_to_en.items():
                res = res.replace(hi_word, en_word)
            return res

    elif transform_type == "audit_factual_consistency":
        dates = re.findall(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", cleaned)
        sections = re.findall(r"\b(?:Section|Sec\.?|धारा)\s*\d+[A-Za-z]*\b", cleaned, re.IGNORECASE)
        audit_lines = ["--- FACTUAL CONSISTENCY REVIEW (NOT VERIFIED) ---"]
        if dates:
            audit_lines.append(f"• Dates requiring review: {', '.join(set(dates))}")
        if sections:
            audit_lines.append(f"• Provisions requiring authoritative verification: {', '.join(set(sections))}")
        audit_lines.append("• This fallback did not compare the draft with case records or verify legal authorities.")
        return f"{cleaned}\n\n" + "\n".join(audit_lines)

    return cleaned


@router.post("/{case_id}/editor/transform", response_model=TransformResponse)
async def transform_selection(
    case_id: UUID,
    payload: DraftTransformRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TransformResponse:
    transformed = []
    try:
        case = await get_authorized_case(case_id, user, db)
        documents = await _load_case_documents(db, case.id)
        agent = await get_legal_drafting_agent(request)
        async for event, data in agent.transform_selection(
            selected_text=payload.selected_text,
            transform_type=payload.transform_type,
            case_documents=documents,
            language=payload.language,
            draft_type=payload.draft_type,
        ):
            if event == "token":
                transformed.append(data.get("delta", ""))
    except Exception as exc:
        logger.warning("Dynamic transform encountered note (%s); applying deterministic statutory rule fallback.", exc)

    result_text = "".join(transformed).strip()
    if not result_text:
        result_text = _fallback_transform(payload.selected_text, payload.transform_type, payload.language)

    return TransformResponse(
        transformed_text=result_text,
        transform_type=payload.transform_type,
        language=payload.language,
    )


@router.post(
    "/{case_id}/editor/verify-citations",
    response_model=CitationAuditReportResponse,
)
async def verify_citations(
    case_id: UUID,
    payload: CitationVerifyRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CitationAuditReportResponse:
    citations = []
    try:
        case = await get_authorized_case(case_id, user, db)
        documents = await _load_case_documents(db, case.id)
        agent = await get_legal_drafting_agent(request)
        results = await agent.verify_full_document_citations(
            draft_text=payload.draft_text,
            case_documents=documents,
            language=payload.language,
        )
        citations = [asdict(result) for result in results]
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Citation audit unavailable (%s); returning unverified syntax scan.", type(exc).__name__)
        # A syntax-only fallback must never claim that a citation was verified.
        text = payload.draft_text or ""
        import re
        sections = re.findall(r"(?:Section|Sec\.|§)\s*(\d+[A-Z]?(?:\s*\([0-9a-z]+\))*)", text, re.IGNORECASE)
        for s in set(sections):
            citations.append({
                "citation": f"Section {s}",
                "status": "unverified",
                "source_title": "",
                "confidence_score": 0.0,
                "verification_notes": "Provision syntax detected; authoritative text and applicability were not checked.",
            })
        placeholders = re.findall(r"\[VERIFY:\s*([^\]]+)\]", text)
        for p in placeholders:
            citations.append({
                "citation": f"[VERIFY: {p}]",
                "status": "fact_missing",
                "source_title": "Case Record Audit",
                "confidence_score": 0.5,
                "verification_notes": f"Missing factual element: {p}",
            })

    statuses = [result.get("status", "unverified") for result in citations]
    return CitationAuditReportResponse(
        total_citations=len(citations),
        verified_with_order=statuses.count("verified_with_order"),
        docket_status_only=statuses.count("docket_status_only"),
        unverified=sum(status in {"unverified", "unverified_citation"} for status in statuses),
        regime_mismatch=sum(
            status in {"regime_mismatch", "statutory_regime_mismatch"}
            for status in statuses
        ),
        fact_missing=statuses.count("fact_missing"),
        citations=citations,
    )


@router.post("/{case_id}/editor/export", response_model=ExportResponse)
async def export_draft(
    case_id: UUID,
    payload: DraftExportRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ExportResponse:
    await get_authorized_case(case_id, user, db)
    content = payload.draft_text
    if payload.include_authorities_index:
        citations = CitationExtractor().extract_unique(content)
        if citations:
            content += "\n\nAUTHORITIES\n" + "\n".join(
                f"- {citation.canonical_citation}" for citation in citations
            )
    return ExportResponse(
        content=content,
        format=payload.format,
        filename=f"legal-draft.{payload.format}",
        language=payload.language,
    )
