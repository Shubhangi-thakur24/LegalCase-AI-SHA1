from __future__ import annotations

import base64
import io
import json
import logging
import re
import uuid
import warnings
from dataclasses import asdict
from datetime import datetime, timezone
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from PIL import Image, UnidentifiedImageError
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.database.models import Analysis, Case, CaseAccess, Document, LegalDocument, LegalDocumentShare, User
from backend.database.models.legal_document import (
    default_footer_config,
    default_header_config,
    default_page_settings,
)
from backend.database.session import get_db
from backend.documents.storage import STORAGE_DIR, _encrypt
from backend.knowledge_graph.nlp.citation_extractor import CitationExtractor
from backend.schemas.legal_editor import (
    CitationAuditReportResponse,
    CitationVerifyRequest,
    DraftExportRequest,
    DraftSaveRequest,
    DraftStreamRequest,
    DraftTransformRequest,
    EditorAssetUploadResponse,
    ExportResponse,
    LegalDocumentCreate,
    LegalDocumentDuplicateRequest,
    LegalDocumentExportRequest,
    LegalDocumentListResponse,
    LegalDocumentResponse,
    LegalDocumentSaveRequest,
    LegalDocumentShareRequest,
    LegalDocumentSummaryResponse,
    LegalDocumentUpdate,
    StandaloneCitationVerifyRequest,
    StandaloneDraftStreamRequest,
    StandaloneTransformRequest,
    TransformResponse,
)
from backend.services.legal_document_export import export_to_docx, export_to_html, export_to_pdf, export_to_txt
from backend.services.legal_document_sanitizer import (
    extract_plain_text_from_editor_json,
    make_preview_excerpt,
    sanitize_rich_html,
)
from backend.services.legal_drafting_factory import get_legal_drafting_agent

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/cases", tags=["Legal Editor"])
workspace_router = APIRouter(prefix="/api/v1/editor", tags=["Legal Editor Workspace"])

_DRAFT_ANALYSIS_TYPE = "legal_editor_draft"
_DRAFT_TAGS = {"b", "strong", "i", "em", "u", "h1", "h2", "ol", "ul", "li", "p", "div", "br"}
_EDITOR_ASSETS_DIR = STORAGE_DIR / "editor_assets"
_MAX_IMAGE_BYTES = 5 * 1024 * 1024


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
            "id": str(getattr(document, "id", "") or ""),
            "filename": getattr(document, "filename", "Case document"),
            "normalized_text": getattr(document, "normalized_text", None) or "",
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

    if transform_type == "convert_to_grounds":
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

    if transform_type == "translate_bilingual":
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
        for hi_word, en_word in hi_to_en.items():
            res = res.replace(hi_word, en_word)
        return res

    if transform_type == "audit_factual_consistency":
        dates = re.findall(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", cleaned)
        sections = re.findall(r"\b(?:Section|Sec\.?|धारा)\s*\d+[A-Za-z]*\b", cleaned, re.IGNORECASE)
        audit_lines = ["--- FACTUAL CONSISTENCY REVIEW (NOT VERIFIED) ---"]
        if dates:
            audit_lines.append(f"• Dates requiring review: {', '.join(set(dates))}")
        if sections:
            audit_lines.append(f"• Provisions requiring authoritative verification: {', '.join(set(sections))}")
        audit_lines.append("• This fallback did not compare the draft with case records or verify legal authorities.")
        return f"{cleaned}\n\n" + "\n".join(audit_lines)

    if transform_type in {"improve_legal_language", "rewrite_selection"}:
        normalized = re.sub(r"\s+", " ", cleaned).strip()
        if not normalized.endswith("."):
            normalized += "."
        return f"It is respectfully submitted that {normalized[0].lower() + normalized[1:]}" if len(normalized) > 1 else normalized

    if transform_type == "summarize_selection":
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if s.strip()]
        return "Summary: " + " ".join(sentences[:2])

    if transform_type == "explain_legal_terminology":
        terms = re.findall(r"\b(?:prima facie|mala fide|habeas corpus|certiorari|mandamus|quo warranto|locus standi|res judicata|sub judice|cognizable|non-bailable|bail|affidavit|caveat|injunction)\b", cleaned, re.IGNORECASE)
        if terms:
            return "Legal terms detected: " + ", ".join(sorted(set(terms))) + ". (Connect AI drafting model for full contextual commentary.)"
        return "No specialized Latin/statutory term detected for glossary lookup in fallback mode."

    if transform_type == "draft_clauses":
        return f"1. NOW THEREFORE, in consideration of the premises stated hereinabove: {cleaned}\n2. Each party undertakes to act strictly in accordance with applicable statutory provisions."

    if transform_type == "suggest_headings":
        return "SUGGESTED DOCUMENT HEADINGS:\n• I. CAUSE TITLE & JURISDICTION\n• II. BRIEF FACTS OF THE MATTER\n• III. LEGAL GROUNDS & SUBMISSIONS\n• IV. PRAYER / RELIEF SOUGHT\n• V. VERIFICATION"

    if transform_type == "check_consistency":
        dates = re.findall(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", cleaned)
        sections = re.findall(r"\b(?:Section|Sec\.?|Art\.?|Article|धारा)\s*\d+[A-Za-z()]*", cleaned, re.IGNORECASE)
        notes = ["CONSISTENCY SCAN (LOCAL):"]
        notes.append(f"• Dates mentioned: {', '.join(sorted(set(dates))) if dates else 'None detected'}")
        notes.append(f"• Statutory references: {', '.join(sorted(set(sections))) if sections else 'None detected'}")
        return "\n".join(notes)

    if transform_type == "identify_missing_sections":
        missing = []
        lower = cleaned.lower()
        for label, pat in (
            ("Cause Title / Court Header", r"court|tribunal|before the"),
            ("Facts / Chronology", r"facts|chronology|background"),
            ("Grounds / Submissions", r"ground|that\s"),
            ("Prayer / Relief Clause", r"prayer|wherefore|relief"),
            ("Verification / Signature", r"verif|sign|advocate|deponent"),
        ):
            if not re.search(pat, lower):
                missing.append(f"• Missing recommended section: {label}")
        return "\n".join(missing) if missing else "All core legal pleading sections appear present."

    return cleaned


@router.post("/{case_id}/editor/transform", response_model=TransformResponse)
async def transform_selection(
    case_id: UUID,
    payload: DraftTransformRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TransformResponse:
    case = await get_authorized_case(case_id, user, db)
    documents = await _load_case_documents(db, case.id)
    transformed = []
    try:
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
    except HTTPException:
        raise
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
        text = payload.draft_text or ""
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


# ---------------------------------------------------------------------------
# Document-centric Legal Editor Workspace endpoints (/api/v1/editor)
# ---------------------------------------------------------------------------


def _sanitize_header_or_footer(cfg: dict[str, Any]) -> dict[str, Any]:
    out = dict(cfg)
    for key in ("contentHtml", "firstPageHtml", "evenPageHtml"):
        if key in out and isinstance(out[key], str):
            out[key] = sanitize_rich_html(out[key])
    logo = out.get("logoDataUrl")
    if logo and isinstance(logo, str):
        if not re.match(r"^data:image/(png|jpeg|jpg|webp);base64,[A-Za-z0-9+/=\s]+$", logo, re.IGNORECASE):
            out["logoDataUrl"] = None
    return out


async def _get_authorized_document(
    document_id: UUID,
    user: User,
    db: AsyncSession,
    *,
    require_edit: bool = False,
    require_owner: bool = False,
) -> tuple[LegalDocument, str]:
    doc = await db.scalar(
        select(LegalDocument).where(
            LegalDocument.id == document_id,
            LegalDocument.deleted_at.is_(None),
        )
    )
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    if doc.user_id == user.id:
        return doc, "OWNER"

    if require_owner:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the document owner can perform this action.")

    share = await db.scalar(
        select(LegalDocumentShare).where(
            LegalDocumentShare.document_id == doc.id,
            LegalDocumentShare.user_id == user.id,
        )
    )
    if share is not None:
        role = (share.role or "VIEWER").strip().upper()
        if require_edit and role != "EDITOR":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Edit permission required for this document.")
        return doc, role

    if doc.case_id is not None:
        try:
            await get_authorized_case(doc.case_id, user, db, allowed_roles={"EDITOR"} if require_edit else None)
            return doc, "EDITOR" if require_edit else "VIEWER"
        except HTTPException as exc:
            if exc.status_code == status.HTTP_403_FORBIDDEN:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Edit permission required for this document.") from exc

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")


async def _case_title_map(db: AsyncSession, case_ids: list[UUID]) -> dict[UUID, str]:
    unique_ids = list({cid for cid in case_ids if cid is not None})
    if not unique_ids:
        return {}
    rows = await db.execute(select(Case.id, Case.title).where(Case.id.in_(unique_ids)))
    return {row[0]: row[1] for row in rows.all()}


def _to_summary(doc: LegalDocument, case_title: str | None, access_role: str) -> LegalDocumentSummaryResponse:
    return LegalDocumentSummaryResponse(
        id=doc.id,
        user_id=doc.user_id,
        case_id=doc.case_id,
        case_title=case_title,
        title=doc.title,
        document_type=doc.document_type,
        language=doc.language,
        preview=make_preview_excerpt(doc.content),
        page_count=doc.page_count or 1,
        autosave_enabled=bool(doc.autosave_enabled),
        version=doc.version or 1,
        last_saved_status=doc.last_saved_status or "SAVED",
        access_role=access_role,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        last_opened_at=doc.last_opened_at,
    )


def _to_detail(doc: LegalDocument, case_title: str | None, access_role: str) -> LegalDocumentResponse:
    summary = _to_summary(doc, case_title, access_role)
    return LegalDocumentResponse(
        **summary.model_dump(),
        content=doc.content or "",
        content_html=doc.content_html,
        editor_json=doc.editor_json,
        page_settings=doc.page_settings or default_page_settings(),
        header_config=doc.header_config or default_header_config(),
        footer_config=doc.footer_config or default_footer_config(),
    )


def _accessible_documents_filter(user: User):
    shared_doc_ids = select(LegalDocumentShare.document_id).where(LegalDocumentShare.user_id == user.id)
    owned_case_ids = select(Case.id).where(Case.owner_id == user.id)
    accessible_case_ids = select(CaseAccess.case_id).where(
        CaseAccess.user_id == user.id,
        CaseAccess.revoked_at.is_(None),
    )
    return and_(
        LegalDocument.deleted_at.is_(None),
        or_(
            LegalDocument.user_id == user.id,
            LegalDocument.id.in_(shared_doc_ids),
            LegalDocument.case_id.in_(owned_case_ids),
            LegalDocument.case_id.in_(accessible_case_ids),
        ),
    )


@workspace_router.post("/documents", response_model=LegalDocumentResponse, status_code=status.HTTP_201_CREATED)
async def create_document(
    payload: LegalDocumentCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalDocumentResponse:
    case_title: str | None = None
    if payload.case_id is not None:
        case = await get_authorized_case(payload.case_id, user, db, allowed_roles={"EDITOR"})
        case_title = case.title

    plain_content = payload.content
    if not plain_content and payload.editor_json:
        plain_content = extract_plain_text_from_editor_json(payload.editor_json)

    now = datetime.now(timezone.utc)
    page_settings = payload.page_settings.model_dump() if payload.page_settings else default_page_settings()
    header_cfg = _sanitize_header_or_footer(payload.header_config.model_dump() if payload.header_config else default_header_config())
    footer_cfg = _sanitize_header_or_footer(payload.footer_config.model_dump() if payload.footer_config else default_footer_config())

    doc = LegalDocument(
        user_id=user.id,
        case_id=payload.case_id,
        title=payload.title.strip() or "Untitled Document",
        document_type=payload.document_type,
        language=payload.language,
        content=plain_content,
        content_html=sanitize_rich_html(payload.content_html) if payload.content_html else None,
        editor_json=payload.editor_json,
        page_settings=page_settings,
        header_config=header_cfg,
        footer_config=footer_cfg,
        page_count=1,
        autosave_enabled=payload.autosave_enabled,
        version=1,
        last_saved_status="SAVED",
        last_opened_at=now,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return _to_detail(doc, case_title, "OWNER")


async def _query_documents(
    *,
    user: User,
    db: AsyncSession,
    q: str | None,
    document_type: str | None,
    case_id: UUID | None,
    sort: str,
    page: int,
    page_size: int,
) -> LegalDocumentListResponse:
    conditions = [_accessible_documents_filter(user)]
    if q and q.strip():
        conditions.append(LegalDocument.title.ilike(f"%{q.strip()}%"))
    if document_type and document_type != "all":
        conditions.append(LegalDocument.document_type == document_type)
    if case_id is not None:
        conditions.append(LegalDocument.case_id == case_id)

    where_clause = and_(*conditions)
    total = int((await db.scalar(select(func.count(LegalDocument.id)).where(where_clause))) or 0)

    order_expr = LegalDocument.updated_at.desc()
    if sort == "recent_created":
        order_expr = LegalDocument.created_at.desc()
    elif sort == "recent_opened":
        order_expr = func.coalesce(LegalDocument.last_opened_at, LegalDocument.updated_at).desc()
    elif sort == "alphabetical":
        order_expr = func.lower(LegalDocument.title).asc()

    offset = (page - 1) * page_size
    rows = (
        await db.scalars(
            select(LegalDocument)
            .where(where_clause)
            .order_by(order_expr)
            .offset(offset)
            .limit(page_size)
        )
    ).all()

    case_titles = await _case_title_map(db, [d.case_id for d in rows if d.case_id is not None])
    items = [
        _to_summary(
            d,
            case_titles.get(d.case_id) if d.case_id else None,
            "OWNER" if d.user_id == user.id else "SHARED",
        )
        for d in rows
    ]
    total_pages = max(1, (total + page_size - 1) // page_size)
    return LegalDocumentListResponse(items=items, total=total, page=page, page_size=page_size, total_pages=total_pages)


@workspace_router.get("/documents", response_model=LegalDocumentListResponse)
async def list_documents(
    q: str | None = Query(default=None, max_length=200),
    document_type: str | None = Query(default=None, max_length=64),
    case_id: UUID | None = Query(default=None),
    sort: str = Query(default="recent_modified", pattern=r"^(recent_modified|recent_created|recent_opened|alphabetical)$"),
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalDocumentListResponse:
    return await _query_documents(
        user=user,
        db=db,
        q=q,
        document_type=document_type,
        case_id=case_id,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@workspace_router.get("/documents/recent", response_model=LegalDocumentListResponse)
async def list_recent_documents(
    q: str | None = Query(default=None, max_length=200),
    document_type: str | None = Query(default=None, max_length=64),
    case_id: UUID | None = Query(default=None),
    sort: str = Query(default="recent_opened", pattern=r"^(recent_modified|recent_created|recent_opened|alphabetical)$"),
    page: int = Query(default=1, ge=1, le=1000),
    page_size: int = Query(default=12, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalDocumentListResponse:
    return await _query_documents(
        user=user,
        db=db,
        q=q,
        document_type=document_type,
        case_id=case_id,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@workspace_router.get("/documents/{document_id}", response_model=LegalDocumentResponse)
async def get_document(
    document_id: UUID,
    touch: bool = Query(default=True),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalDocumentResponse:
    doc, access_role = await _get_authorized_document(document_id, user, db)
    if touch:
        doc.last_opened_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(doc)
    case_titles = await _case_title_map(db, [doc.case_id] if doc.case_id else [])
    return _to_detail(doc, case_titles.get(doc.case_id) if doc.case_id else None, access_role)


@workspace_router.patch("/documents/{document_id}", response_model=LegalDocumentResponse)
async def update_document(
    document_id: UUID,
    payload: LegalDocumentUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalDocumentResponse:
    doc, access_role = await _get_authorized_document(document_id, user, db, require_edit=True)
    if payload.expected_version is not None and doc.version != payload.expected_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "version_conflict",
                "message": "This document was updated elsewhere. Reload or resolve the conflict before saving.",
                "current_version": doc.version,
            },
        )

    if payload.clear_case:
        doc.case_id = None
    elif payload.case_id is not None:
        await get_authorized_case(payload.case_id, user, db, allowed_roles={"EDITOR"})
        doc.case_id = payload.case_id

    if payload.title is not None:
        doc.title = payload.title.strip() or "Untitled Document"
    if payload.document_type is not None:
        doc.document_type = payload.document_type
    if payload.language is not None:
        doc.language = payload.language
    if payload.page_settings is not None:
        doc.page_settings = payload.page_settings.model_dump()
    if payload.header_config is not None:
        doc.header_config = _sanitize_header_or_footer(payload.header_config.model_dump())
    if payload.footer_config is not None:
        doc.footer_config = _sanitize_header_or_footer(payload.footer_config.model_dump())
    if payload.autosave_enabled is not None:
        doc.autosave_enabled = payload.autosave_enabled

    doc.version = (doc.version or 1) + 1
    await db.commit()
    await db.refresh(doc)
    case_titles = await _case_title_map(db, [doc.case_id] if doc.case_id else [])
    return _to_detail(doc, case_titles.get(doc.case_id) if doc.case_id else None, access_role)


@workspace_router.post("/documents/{document_id}/save", response_model=LegalDocumentResponse)
async def save_document(
    document_id: UUID,
    payload: LegalDocumentSaveRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalDocumentResponse:
    doc, access_role = await _get_authorized_document(document_id, user, db, require_edit=True)
    if (
        not payload.force_overwrite
        and payload.expected_version is not None
        and doc.version != payload.expected_version
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "version_conflict",
                "message": "Another update was saved since you opened this version.",
                "current_version": doc.version,
                "updated_at": doc.updated_at.isoformat() if doc.updated_at else None,
            },
        )

    if payload.title is not None:
        doc.title = payload.title.strip() or "Untitled Document"
    if payload.document_type is not None:
        doc.document_type = payload.document_type
    if payload.language is not None:
        doc.language = payload.language

    plain_content = payload.content
    if not plain_content and payload.editor_json:
        plain_content = extract_plain_text_from_editor_json(payload.editor_json)
    doc.content = plain_content
    if payload.content_html is not None:
        doc.content_html = sanitize_rich_html(payload.content_html)
    if payload.editor_json is not None:
        doc.editor_json = payload.editor_json
    if payload.page_settings is not None:
        doc.page_settings = payload.page_settings.model_dump()
    if payload.header_config is not None:
        doc.header_config = _sanitize_header_or_footer(payload.header_config.model_dump())
    if payload.footer_config is not None:
        doc.footer_config = _sanitize_header_or_footer(payload.footer_config.model_dump())
    doc.page_count = max(1, payload.page_count)
    if payload.autosave_enabled is not None:
        doc.autosave_enabled = payload.autosave_enabled

    doc.version = (doc.version or 1) + 1
    doc.last_saved_status = "SAVED"
    await db.commit()
    await db.refresh(doc)
    case_titles = await _case_title_map(db, [doc.case_id] if doc.case_id else [])
    return _to_detail(doc, case_titles.get(doc.case_id) if doc.case_id else None, access_role)


@workspace_router.post("/documents/{document_id}/duplicate", response_model=LegalDocumentResponse, status_code=status.HTTP_201_CREATED)
async def duplicate_document(
    document_id: UUID,
    payload: LegalDocumentDuplicateRequest | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalDocumentResponse:
    src, _ = await _get_authorized_document(document_id, user, db)
    copy_title = (payload.title.strip() if payload and payload.title else f"Copy of {src.title}")[:255]
    now = datetime.now(timezone.utc)
    clone = LegalDocument(
        user_id=user.id,
        case_id=src.case_id,
        title=copy_title,
        document_type=src.document_type,
        language=src.language,
        content=src.content,
        content_html=src.content_html,
        editor_json=src.editor_json,
        page_settings=src.page_settings or default_page_settings(),
        header_config=src.header_config or default_header_config(),
        footer_config=src.footer_config or default_footer_config(),
        page_count=src.page_count or 1,
        autosave_enabled=src.autosave_enabled,
        version=1,
        last_saved_status="SAVED",
        last_opened_at=now,
    )
    db.add(clone)
    await db.commit()
    await db.refresh(clone)
    case_titles = await _case_title_map(db, [clone.case_id] if clone.case_id else [])
    return _to_detail(clone, case_titles.get(clone.case_id) if clone.case_id else None, "OWNER")


@workspace_router.delete("/documents/{document_id}")
async def delete_document(
    document_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    doc, _ = await _get_authorized_document(document_id, user, db, require_owner=True)
    doc.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    return {"deleted": True, "id": str(doc.id)}


@workspace_router.post("/documents/{document_id}/share")
async def share_document(
    document_id: UUID,
    payload: LegalDocumentShareRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    doc, _ = await _get_authorized_document(document_id, user, db, require_owner=True)
    target = await db.scalar(select(User).where(func.lower(User.email) == payload.email.strip().lower()))
    if target is None or not target.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target user not found")
    if target.id == user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You already own this document.")

    existing = await db.scalar(
        select(LegalDocumentShare).where(
            LegalDocumentShare.document_id == doc.id,
            LegalDocumentShare.user_id == target.id,
        )
    )
    if existing is None:
        existing = LegalDocumentShare(document_id=doc.id, user_id=target.id, role=payload.role)
        db.add(existing)
    else:
        existing.role = payload.role
    await db.commit()
    return {"shared": True, "user_id": str(target.id), "role": existing.role}


@workspace_router.post("/documents/{document_id}/export")
async def export_document(
    document_id: UUID,
    payload: LegalDocumentExportRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    doc, _ = await _get_authorized_document(document_id, user, db)
    page_settings = doc.page_settings or default_page_settings()
    header_cfg = doc.header_config or default_header_config()
    footer_cfg = doc.footer_config or default_footer_config()
    safe_base = re.sub(r"[^A-Za-z0-9._-]+", "_", (doc.title or "document").strip()).strip("_") or "document"

    if payload.format == "docx":
        data, export_warnings = export_to_docx(
            title=doc.title,
            content=doc.content or "",
            editor_json=doc.editor_json,
            page_settings=page_settings,
            header_config=header_cfg,
            footer_config=footer_cfg,
            include_authorities_index=payload.include_authorities_index,
        )
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        filename = f"{safe_base}.docx"
    elif payload.format == "pdf":
        data, export_warnings = export_to_pdf(
            title=doc.title,
            content=doc.content or "",
            editor_json=doc.editor_json,
            page_settings=page_settings,
            header_config=header_cfg,
            footer_config=footer_cfg,
            include_authorities_index=payload.include_authorities_index,
        )
        media_type = "application/pdf"
        filename = f"{safe_base}.pdf"
    elif payload.format == "html":
        data, export_warnings = export_to_html(
            title=doc.title,
            content=doc.content or "",
            editor_json=doc.editor_json,
            content_html=doc.content_html,
            page_settings=page_settings,
            header_config=header_cfg,
            footer_config=footer_cfg,
            include_authorities_index=payload.include_authorities_index,
        )
        media_type = "text/html; charset=utf-8"
        filename = f"{safe_base}.html"
    else:
        data, export_warnings = export_to_txt(
            content=doc.content or "",
            include_authorities_index=payload.include_authorities_index,
        )
        media_type = "text/plain; charset=utf-8"
        filename = f"{safe_base}.txt"

    headers = {
        "Content-Disposition": f"attachment; filename=\"{filename}\"; filename*=UTF-8''{quote(filename)}",
        "X-Export-Warnings": json.dumps(export_warnings),
        "Access-Control-Expose-Headers": "Content-Disposition, X-Export-Warnings",
    }
    return Response(content=data, media_type=media_type, headers=headers)


@workspace_router.post("/assets", response_model=EditorAssetUploadResponse)
async def upload_editor_image_asset(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
) -> EditorAssetUploadResponse:
    raw = await file.read(_MAX_IMAGE_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded image file is empty.")
    if len(raw) > _MAX_IMAGE_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Image size must not exceed 5 MB.")

    ext = Path(file.filename or "image.png").suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only PNG, JPEG, and WebP images are supported.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as img:
                img.load()
                width, height = img.size
                if width <= 0 or height <= 0 or width * height > 25_000_000:
                    raise ValueError("Image dimensions exceed safe limit.")
                out_buf = io.BytesIO()
                if img.mode in ("RGBA", "LA", "P") or ext == ".png":
                    img.save(out_buf, format="PNG", optimize=True)
                    mime_type = "image/png"
                    out_ext = ".png"
                else:
                    if img.mode != "RGB":
                        img = img.convert("RGB")
                    img.save(out_buf, format="JPEG", quality=88, optimize=True)
                    mime_type = "image/jpeg"
                    out_ext = ".jpg"
    except (UnidentifiedImageError, ValueError, Image.DecompressionBombWarning) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid image file: {exc}") from exc

    clean_bytes = out_buf.getvalue()
    asset_id = str(uuid.uuid4())
    user_dir = _EDITOR_ASSETS_DIR / str(user.id)
    user_dir.mkdir(parents=True, exist_ok=True)
    storage_name = f"{asset_id}{out_ext}"
    (user_dir / storage_name).write_bytes(_encrypt(clean_bytes, storage_name))

    b64 = base64.b64encode(clean_bytes).decode("ascii")
    return EditorAssetUploadResponse(
        asset_id=asset_id,
        mime_type=mime_type,
        width=width,
        height=height,
        size_bytes=len(clean_bytes),
        data_url=f"data:{mime_type};base64,{b64}",
    )


@workspace_router.post("/ai/draft/stream")
async def standalone_stream_draft(
    payload: StandaloneDraftStreamRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    case_title = "Standalone Legal Document"
    documents: list[dict] = []
    if payload.case_id is not None:
        case = await get_authorized_case(payload.case_id, user, db)
        case_title = case.title
        documents = await _load_case_documents(db, case.id)

    agent = await get_legal_drafting_agent(request)

    async def events():
        try:
            async for name, data in agent.stream_draft(
                case_id=str(payload.case_id or "standalone"),
                case_title=case_title,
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
            logger.exception("Standalone legal draft stream failed.")
            yield 'event: error\ndata: {"message":"Draft generation failed"}\n\n'

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@workspace_router.post("/ai/transform", response_model=TransformResponse)
async def standalone_transform(
    payload: StandaloneTransformRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TransformResponse:
    documents: list[dict] = []
    if payload.case_id is not None:
        case = await get_authorized_case(payload.case_id, user, db)
        documents = await _load_case_documents(db, case.id)

    agent_supported = {
        "strengthen_with_precedent",
        "translate_bilingual",
        "convert_to_grounds",
        "audit_factual_consistency",
    }
    transformed: list[str] = []
    try:
        agent = await get_legal_drafting_agent(request)
        if payload.transform_type in agent_supported:
            async for event, data in agent.transform_selection(
                selected_text=payload.selected_text,
                transform_type=payload.transform_type,
                case_documents=documents,
                language=payload.language,
                draft_type=payload.draft_type,
            ):
                if event == "token":
                    transformed.append(data.get("delta", ""))
        elif getattr(agent, "llm", None) is not None and hasattr(agent.llm, "generate"):
            prompts = {
                "improve_legal_language": "Improve the formal Indian legal drafting precision and clarity of the following text without altering its factual meaning.",
                "rewrite_selection": "Rewrite the following legal passage cleanly in formal court-ready prose.",
                "summarize_selection": "Provide a concise legal summary of the following passage.",
                "explain_legal_terminology": "Explain the legal terms, statutory references, and procedural implications in the following passage in plain language.",
                "draft_clauses": "Draft clear, enforceable numbered legal clauses based on the following instructions or text.",
                "suggest_headings": "Suggest structured legal document headings and subheadings for the following text.",
                "check_consistency": "Check the following legal text for internal consistency in dates, party names, numbers, and statutory citations.",
                "identify_missing_sections": "Identify missing formal sections or procedural elements in the following legal document.",
            }
            instruction = prompts.get(payload.transform_type, "Assist with this legal text.")
            lang_note = "Respond in Hindi (Devanagari)." if payload.language == "hi" else "Respond in English."
            prompt = f"{instruction} {lang_note}\n\nTEXT:\n{payload.selected_text}"
            llm_out = await agent.llm.generate(prompt)
            if isinstance(llm_out, str) and llm_out.strip():
                transformed.append(llm_out.strip())
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Standalone AI transform fallback (%s)", exc)

    result_text = "".join(transformed).strip()
    if not result_text:
        result_text = _fallback_transform(payload.selected_text, payload.transform_type, payload.language)

    return TransformResponse(
        transformed_text=result_text,
        transform_type=payload.transform_type,
        language=payload.language,
    )


@workspace_router.post("/ai/verify-citations", response_model=CitationAuditReportResponse)
async def standalone_verify_citations(
    payload: StandaloneCitationVerifyRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CitationAuditReportResponse:
    documents: list[dict] = []
    if payload.case_id is not None:
        case = await get_authorized_case(payload.case_id, user, db)
        documents = await _load_case_documents(db, case.id)

    citations: list[dict[str, Any]] = []
    try:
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
        logger.warning("Standalone citation audit fallback (%s)", type(exc).__name__)
        text = payload.draft_text or ""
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
        unverified=sum(s in {"unverified", "unverified_citation"} for s in statuses),
        regime_mismatch=sum(s in {"regime_mismatch", "statutory_regime_mismatch"} for s in statuses),
        fact_missing=statuses.count("fact_missing"),
        citations=citations,
    )
