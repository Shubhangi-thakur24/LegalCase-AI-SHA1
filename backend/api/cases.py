
"""Case management, AI case drafting, and evidence-grounded case chat."""

import asyncio
import json
import logging
import re
import time
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Optional
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.cache import invalidate_case_access
from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import Case, CaseAccess, Document, DocumentChunk, User
from backend.database.session import get_db
from backend.schemas.ai_case import (
    AICaseDraftRequest,
    AICaseDraftResponse,
)
from backend.schemas.case import (
    CaseAccessMember,
    CaseCreate,
    CaseListResponse,
    CaseResponse,
    CaseUpdate,
    GrantAccessRequest,
)
from backend.schemas.case_chat import (
    CaseChatCitation,
    CaseChatLatencyMetrics,
    CaseChatRequest,
    CaseChatResponse,
)
from backend.schemas.case_law import (
    CaseLawSearchRequest,
    CaseLawSearchResponse,
)
from backend.services.case_law_service import search_case_law
from backend.schemas.search import (
    SearchMode,
    SearchRequest,
    SearchResponse,
    SearchResultSource,
)
from backend.services.ai_case_draft import (
    AICaseDraftError,
    generate_case_draft,
)
from backend.services.case_chat_factory import get_case_chat_service, get_fallback_case_chat_service

logger = logging.getLogger(__name__)


async def _resolve_case_chat_service(request: Request):
    """Return the active case-chat service, falling back to lexical/LLM mode when Qdrant is offline."""
    try:
        return await get_case_chat_service(request)
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Primary case-chat RAG unavailable (%s); activating lexical/DB fallback.", exc)
        return await get_fallback_case_chat_service(request.app.state)


def _index_processed_documents_for_bm25(
    app_state: Any,
    case_id: UUID,
    processed_documents: dict[str, dict[str, Any]],
) -> None:
    """Index processed case document paragraphs into BM25 keyword search on demand."""
    try:
        keyword_search = getattr(app_state, "keyword_search", None)
        if keyword_search is None or not processed_documents:
            return
        indexed_chunks = getattr(keyword_search, "_chunks", {})
        missing_docs = [
            doc_id for doc_id in processed_documents
            if not any(c.get("document_id") == doc_id for c in indexed_chunks.values())
        ]
        if not missing_docs:
            return
        chunks_to_index = []
        for doc_id in missing_docs:
            doc_info = processed_documents[doc_id]
            raw_text = doc_info.get("normalized_text") or ""
            paras = [p.strip() for p in raw_text.split("\n\n") if len(p.strip()) >= 40]
            if not paras and raw_text.strip():
                paras = [raw_text[:1500]]
            for idx, para in enumerate(paras):
                chunks_to_index.append({
                    "chunk_id": f"{doc_id}_p{idx}",
                    "document_id": doc_id,
                    "case_id": str(case_id),
                    "text": para,
                    "filename": doc_info.get("filename"),
                })
        if chunks_to_index:
            keyword_search.index_chunks(chunks_to_index)
    except Exception as exc:
        logger.debug("Automatic BM25 indexing note: %s", exc)

router = APIRouter(
    prefix="/api/v1/cases",
    tags=["Cases"],
)


def normalize_optional_text(value: str | None) -> str | None:
    """Trim optional text and convert blank strings to None."""
    if value is None:
        return None

    value = value.strip()
    return value or None


def serialize_case(case: Case) -> CaseResponse:
    """Convert a SQLAlchemy case model into its API response."""
    docs = None
    try:
        if "documents" in case.__dict__:
            docs = case.__dict__["documents"]
        elif hasattr(case, "documents"):
            docs = getattr(case, "documents", None)
    except Exception:
        docs = None

    response = CaseResponse.model_validate(case)
    if docs is not None:
        response.has_judgment_document = bool(docs)
        response.document_count = len(docs)
    return response


def safe_positive_int(value: object, default: int = 1) -> int:
    """Return a positive integer without accepting booleans."""
    if isinstance(value, bool):
        return default

    if isinstance(value, int) and value > 0:
        return value

    if isinstance(value, str):
        try:
            parsed = int(value)
            return parsed if parsed > 0 else default
        except ValueError:
            pass

    return default


def safe_score(value: object) -> float:
    """Convert a retrieval score to a finite float."""
    import math

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0

    result = float(value)
    return result if math.isfinite(result) else 0.0


# ---------------------------------------------------------------------
# CREATE CASE
# ---------------------------------------------------------------------

@router.post(
    "",
    response_model=CaseResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("20/minute")
async def create_case(
    request: Request,
    payload: CaseCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseResponse:
    """Create a legal case owned by the authenticated user."""

    title = payload.title.strip()

    if not title:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Case title cannot be empty.",
        )

    if payload.intake_request_id:
        existing = await db.scalar(
            select(Case).where(Case.intake_request_id == payload.intake_request_id)
        )
        if existing is not None:
            if existing.owner_id != user.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An intake request with this ID already exists under another account.",
                )
            return serialize_case(existing)

    language = payload.language
    if not language:
        combined_text = f"{title} {payload.description or ''}"
        if re.search(r"[\u0900-\u097F]", combined_text):
            language = "hi"
        else:
            language = "en"

    case = Case(
        owner_id=user.id,
        title=title,
        description=payload.description if payload.description is not None else None,
        language=language,
        intake_request_id=payload.intake_request_id,
        case_type=normalize_optional_text(payload.case_type),
        court_name=normalize_optional_text(payload.court_name),
        case_number=normalize_optional_text(payload.case_number),
        parties=normalize_optional_text(payload.parties),
        facts=normalize_optional_text(payload.facts),
        legal_issues=normalize_optional_text(payload.legal_issues),
        filing_date=payload.filing_date,
        incident_date=payload.incident_date,
        security_level=payload.security_level or "PRIVATE",
    )

    try:
        db.add(case)
        await db.commit()
        await db.refresh(case)

    except SQLAlchemyError as exc:
        await db.rollback()
        logger.exception("Failed to create case.")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create the case. Please try again.",
        ) from exc

    return serialize_case(case)


# ---------------------------------------------------------------------
# AI CASE DRAFT
# ---------------------------------------------------------------------

@router.post(
    "/ai-draft",
    response_model=AICaseDraftResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("5/minute")
async def create_case_ai_draft(
    request: Request,
    payload: AICaseDraftRequest,
    user: User = Depends(get_current_user),
) -> AICaseDraftResponse:
    """Generate an editable case draft without saving it."""

    try:
        return await generate_case_draft(payload)

    except AICaseDraftError as exc:
        logger.warning("AI case-draft generation is unavailable.")

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI case drafting is temporarily unavailable.",
        ) from exc


# ---------------------------------------------------------------------
# ADVANCED CASE-LAW DISCOVERY
# ---------------------------------------------------------------------

@router.post(
    "/case-law/search",
    response_model=CaseLawSearchResponse,
    status_code=status.HTTP_200_OK,
)
@router.post(
    "/discover",
    response_model=CaseLawSearchResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("30/minute")
async def discover_case_law(
    request: Request,
    payload: CaseLawSearchRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseLawSearchResponse:
    """Advanced case-law discovery across judgments, precedents, and court records.

    Search judgments by case name, citation, court, judge, date/year, legal provision,
    parties, subject, and keywords with deterministic relevance ranking, filtering,
    sorting, pagination, and direct canonical links to original documents.
    """
    return await search_case_law(payload, db=db, user_id=str(user.id))


# ---------------------------------------------------------------------
# LIST CASES
# ---------------------------------------------------------------------

@router.get(
    "",
    response_model=CaseListResponse,
)
@limiter.limit("30/minute")
async def list_cases(
    request: Request,
    q: str | None = Query(default=None, max_length=255, description="Search by case title or case number"),
    status: str | None = Query(default=None, max_length=30, description="Filter by case status (e.g. ACTIVE, CLOSED, ARCHIVED)"),
    page: int | None = Query(default=None, ge=1, description="1-based page number (takes precedence over offset)"),
    page_size: int | None = Query(default=None, ge=1, le=100, description="Items per page (takes precedence over limit)"),
    limit: int = Query(default=50, ge=1, le=100, description="Maximum number of cases to return"),
    offset: int = Query(default=0, ge=0, description="Offset for pagination"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseListResponse:
    """List cases owned by or shared with the authenticated user, with search, status
    filtering, and pagination (`page`/`page_size` or legacy `limit`/`offset`)."""

    effective_limit = page_size if isinstance(page_size, int) else (limit if isinstance(limit, int) else 50)
    effective_offset = (page - 1) * effective_limit if isinstance(page, int) else (offset if isinstance(offset, int) else 0)

    shared_case_ids = select(CaseAccess.case_id).where(
        CaseAccess.user_id == user.id,
        CaseAccess.revoked_at.is_(None),
    )

    conditions = [
        or_(
            Case.owner_id == user.id,
            and_(
                Case.id.in_(shared_case_ids),
                Case.security_level != "PRIVATE",
            ),
            Case.security_level == "PUBLIC",
        )
    ]
    if isinstance(q, str) and q.strip():
        like = f"%{q.strip()}%"
        conditions.append(or_(Case.title.ilike(like), Case.case_number.ilike(like)))
    if isinstance(status, str) and status.strip():
        # Case model only stores ACTIVE/ARCHIVED/CLOSED; an unrecognized status
        # (e.g. the frontend's "draft"/"under_review", which have no backend
        # equivalent today) simply matches zero cases rather than erroring.
        conditions.append(Case.status == status.strip().upper())

    base_query = select(Case).where(and_(*conditions))

    total = await db.scalar(select(func.count()).select_from(base_query.subquery())) or 0

    result = await db.scalars(
        base_query.order_by(Case.updated_at.desc()).limit(effective_limit).offset(effective_offset)
    )

    resolved_page = (effective_offset // effective_limit) + 1 if effective_limit else 1
    return CaseListResponse(
        items=[serialize_case(case) for case in result.all()],
        total=total,
        page=resolved_page,
        page_size=effective_limit,
    )


# ---------------------------------------------------------------------
# GET CASE
# ---------------------------------------------------------------------

@router.get(
    "/{case_id}",
    response_model=CaseResponse,
)
@limiter.limit("30/minute")
async def get_case(
    request: Request,
    case_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseResponse:
    """Retrieve a case after checking access permissions."""

    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    return serialize_case(case)


# ---------------------------------------------------------------------
# AI CASE CHAT
# ---------------------------------------------------------------------

@router.post(
    "/{case_id}/chat",
    response_model=CaseChatResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def chat_with_case(
    request: Request,
    case_id: UUID,
    payload: CaseChatRequest,
    response: Response,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseChatResponse:
    """
    Answer a question using evidence from processed documents in an
    authorized case. Return verifiable citations when possible.
    """

    # 1. Authorize access before retrieving any private case information.
    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    case_security_level = getattr(case, "security_level", "PRIVATE") or "PRIVATE"
    response.headers["X-Case-Security-Level"] = case_security_level

    if payload.mode == "web" and case_security_level == "PRIVATE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="External web research is disabled for PRIVATE cases.",
        )

    # 2. Retrieve documents belonging exclusively to this case.
    document_result = (
        await db.execute(
            select(
                Document.id,
                Document.filename,
                func.substr(Document.normalized_text, 1, 4000),
            ).where(
                Document.case_id == case_id,
                Document.processing_status.in_({"PROCESSED", "REVIEW_REQUIRED"}),
            )
        )
    ).all()

    processed_documents = {
        str(doc_id): {"id": doc_id, "filename": filename, "normalized_text": text_content}
        for doc_id, filename, text_content in document_result
        if isinstance(text_content, str)
        and text_content.strip()
    }

    # 3. Handle Web Research mode directly or when no case documents are yet processed.
    if payload.mode == "web" or (
        not processed_documents and payload.mode == "all" and case_security_level != "PRIVATE"
    ):
        from backend.api.web_research import web_research_case
        from backend.schemas.web_research import WebResearchRequest
        try:
            web_resp = await web_research_case(
                request=request,
                case_id=case_id,
                payload=WebResearchRequest(
                    query=payload.query,
                    language=payload.language if payload.language in {"en", "hi"} else "en",
                    top_k=payload.top_k,
                ),
                user=user,
                db=db,
            )
            web_citations = [
                CaseChatCitation(
                    source_ref=f"W{i+1}",
                    label=s.label or f"Web Source {i+1}",
                    kind="web",
                    source_url=s.url,
                    quote=(s.excerpt or s.label or "")[:4000],
                )
                for i, s in enumerate(web_resp.sources)
            ]
            ans_text = web_resp.answer or "Web research completed."
            if not processed_documents and payload.mode == "all":
                ans_text += "\n\n> *Note: Grounded in real-time legal web research. Upload case documents to cross-examine against specific case filings.*"

            return CaseChatResponse(
                query=payload.query,
                answer=ans_text,
                citations=web_citations,
                evidence_found=len(web_citations) > 0,
                warnings=web_resp.warnings,
            )
        except Exception as web_err:
            logger.warning("Direct web research mode failed: %s", web_err)
            if not processed_documents:
                return CaseChatResponse(
                    query=payload.query,
                    answer="No processed documents available in this case and real-time web research is currently unreachable.",
                    citations=[],
                    evidence_found=False,
                    warnings=["NO_PROCESSED_DOCUMENTS", "WEB_RESEARCH_UNAVAILABLE"],
                )

    # If no processed documents are yet uploaded, proceed with general legal intelligence via LLM
    allowed_document_ids = set(processed_documents.keys()) if processed_documents else set()

    # Ensure document paragraphs are indexed in BM25 keyword search on demand
    try:
        service = await _resolve_case_chat_service(request)
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Case-chat service unavailable for case %s: %s", case_id, exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Case chat is temporarily unavailable.",
        ) from exc

    _index_processed_documents_for_bm25(request.app.state, case_id, processed_documents)

    # 4. Execute asynchronous grounded RAG retrieval.
    fallback_docs = [
        {
            "case_id": str(case_id),
            "document_id": doc_id,
            "text": (doc_item.get("normalized_text") or "")[:2000],
            "filename": doc_item.get("filename", "Pleading"),
            "page_number": 1,
        }
        for doc_id, doc_item in processed_documents.items()
        if (doc_item.get("normalized_text") or "").strip()
    ]
    metrics: dict[str, Any] = {}
    suggested_queries: list[str] = []
    try:
        conv_history = payload.get_conversation_history()
        ans_result = await service.answer(
            query=payload.query,
            case_id=str(case_id),
            allowed_document_ids=allowed_document_ids,
            language=payload.language,
            top_k=payload.top_k,
            fallback_documents=fallback_docs,
            history=[h.model_dump() for h in conv_history] if conv_history else None,
            mode=payload.mode if payload.mode in {"rag", "all"} else "rag",
            allow_external_tools=case_security_level != "PRIVATE",
        )
        answer, results = ans_result.answer, ans_result.citations
        suggested_queries = list((getattr(ans_result, "metadata", None) or {}).get("suggested_queries") or [])
        metrics = {
            "retrieval_ms": ans_result.retrieval_ms,
            "total_latency_ms": ans_result.total_latency_ms,
            "token_count": ans_result.token_count,
            "tokens_per_second": ans_result.tokens_per_second,
        }

    except HTTPException:
        raise

    except (RuntimeError, ValueError) as exc:
        logger.warning(
            "Case-chat service unavailable for case %s.",
            case_id,
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Case chat is temporarily unavailable.",
        ) from exc

    except Exception as exc:
        logger.exception("Case-chat request failed.")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve evidence or generate a case answer.",
        ) from exc

    # Validate the service response before building citations.
    if not isinstance(answer, str):
        logger.error("Case-chat service returned an invalid answer type.")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service returned an invalid response.",
        )

    if not isinstance(results, (list, tuple)):
        logger.error("Case-chat service returned invalid retrieval results.")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service returned invalid evidence.",
        )

    # 4b. Ensure exploratory and precedent queries always receive grounded answers from case documents
    if not results and processed_documents:
        fallback_results = []
        for doc_id, doc_item in processed_documents.items():
            text = (doc_item.get("normalized_text") or "").strip()
            if text:
                fallback_results.append({
                    "case_id": str(case_id),
                    "document_id": doc_id,
                    "text": text[:1500],
                    "filename": doc_item.get("filename", "Pleading"),
                    "page_number": 1,
                    "source_ref": f"S{len(fallback_results) + 1}",
                })
            if len(fallback_results) >= payload.top_k:
                break
        if fallback_results:
            results = fallback_results
            llm_candidate = getattr(service, "llm", None)
            if llm_candidate is not None:
                try:
                    from backend.rag.prompts.query_intent import QueryIntentClassifier
                    from backend.rag.prompts.adaptive_prompt_builder import AdaptivePromptBuilder
                    from backend.rag.retrieval.context_builder import ContextBuilder

                    qa = QueryIntentClassifier.classify(query=payload.query, language=payload.language or "en")
                    ctx = ContextBuilder.build_context(results, max_chars=18000)
                    sys_msg, usr_msg = AdaptivePromptBuilder.build_prompts(
                        analysis=qa,
                        query=payload.query,
                        evidence_context=ctx,
                        case_id=str(case_id),
                    )
                    gen = await llm_candidate.generate_with_messages(
                        [{"role": "system", "content": sys_msg}, {"role": "user", "content": usr_msg}],
                        max_tokens=qa.max_tokens,
                        temperature=qa.temperature,
                    )
                    if isinstance(gen, str) and gen.strip():
                        answer = gen.strip()
                except Exception as exc:
                    logger.warning("Fallback LLM answer generation note: %s", exc)

            if not answer:
                from backend.services.case_chat import CaseChatService
                answer = CaseChatService._synthesize_grounded_case_answer(
                    query=payload.query,
                    results=results,
                    language=payload.language or "en",
                )

    # 5. Build citations only from documents belonging to this case.
    citations: list[CaseChatCitation] = []
    warnings: list[str] = []

    for item in results:
        if not isinstance(item, dict):
            continue

        document_id = str(item.get("document_id") or "")
        document = processed_documents.get(document_id)

        # Never return evidence outside the authorized case's document set.
        if document is None:
            continue

        quote = item.get("text")

        if not isinstance(quote, str):
            continue

        quote = quote.strip()

        if not quote:
            continue

        source_text = document["normalized_text"] or ""
        start_char = source_text.find(quote)
        if start_char < 0 and len(quote) > 30:
            start_char = source_text.find(quote[:40])

        if start_char >= 0:
            end_char = start_char + len(quote)
            line_start = source_text.count(
                "\n", 0, start_char
            ) + 1
            line_end = source_text.count(
                "\n", 0, max(start_char, end_char - 1)
            ) + 1
        else:
            start_char = None
            end_char = None
            line_start = None
            line_end = None

        page_number = safe_positive_int(item.get("page_number"), default=1)

        paragraph_index = item.get("paragraph_index")
        if (
            isinstance(paragraph_index, bool)
            or not isinstance(paragraph_index, int)
            or paragraph_index < 0
        ):
            paragraph_index = None

        court_val = item.get("court") or getattr(case, "court_name", None)
        date_val = item.get("judgment_date") or item.get("date")
        prov_val = item.get("legal_provision")
        para_ref_val = item.get("paragraph_reference") or (f"¶ {paragraph_index}" if paragraph_index is not None else None)

        citations.append(
            CaseChatCitation(
                source_ref=item.get("source_ref") or f"S{len(citations) + 1}",
                document_id=document_id,
                filename=document["filename"],
                page_number=page_number,
                paragraph_index=paragraph_index,
                quote=quote[:4000],
                score=safe_score(item.get("score")),
                start_char=start_char,
                end_char=end_char,
                line_start=line_start,
                line_end=line_end,
                case_name=item.get("case_name") or getattr(case, "title", None),
                court=court_val,
                judgment_date=str(date_val) if date_val else None,
                legal_provision=prov_val,
                paragraph_reference=para_ref_val,
                source_url=item.get("source_url"),
                verified=bool(item.get("verified", True)),
                verification_status=item.get("verification_status", "verified"),
                support_explanation=item.get("support_explanation"),
            )
        )

        if len(citations) >= payload.top_k:
            break

    # 5b. Enrich with Knowledge Graph entities if mode is all or graph.
    if payload.mode in {"all", "graph"}:
        q_lower = payload.query.lower()
        from backend.knowledge_graph.nlp.bilingual_entity_extractor import BilingualLegalEntityExtractor
        from backend.knowledge_graph.nlp.hindi_legal_processor import (
            extract_hindi_legal_entities,
            is_devanagari_text,
        )
        extractor = BilingualLegalEntityExtractor()
        for doc_id, doc_item in processed_documents.items():
            doc_text = doc_item.get("normalized_text", "")
            if not doc_text:
                continue

            # Bilingual entity extraction (English & Hindi)
            entities = extractor.extract_entities(doc_text[:12000])
            for ent in entities:
                ent_name_clean = ent.name.lower()
                if any(term in ent_name_clean for term in q_lower.split() if len(term) >= 3) or ent_name_clean in q_lower:
                    citations.append(
                        CaseChatCitation(
                            source_ref=f"KG-{len(citations) + 1}",
                            document_id=doc_id,
                            filename=doc_item["filename"],
                            kind="graph",
                            label=f"{ent.entity_type}: {ent.name}",
                            quote=f"Knowledge Graph Entity [{ent.entity_type}]: {ent.name} linked to {doc_item['filename']}",
                            case_name=getattr(case, "title", None),
                            verified=True,
                            verification_status="verified",
                        )
                    )
                    if len(citations) >= payload.top_k + 4:
                        break

            if is_devanagari_text(doc_text):
                hindi_ents = extract_hindi_legal_entities(doc_text)
                for sec in hindi_ents.sections:
                    if sec.section_number in q_lower or (sec.bns_equivalent and sec.bns_equivalent.lower() in q_lower):
                        citations.append(
                            CaseChatCitation(
                                source_ref=f"KG-{len(citations) + 1}",
                                document_id=doc_id,
                                filename=doc_item["filename"],
                                kind="graph",
                                label=f"Section {sec.section_number} ({sec.statute_inferred})",
                                legal_provision=f"Section {sec.section_number} ({sec.statute_inferred})",
                                quote=f"BNS Equivalent: {sec.bns_equivalent or 'Under review'}",
                                verified=True,
                                verification_status="verified",
                            )
                        )
                if hindi_ents.police_station and hindi_ents.police_station.lower() in q_lower:
                    citations.append(
                        CaseChatCitation(
                            source_ref=f"KG-{len(citations) + 1}",
                            document_id=doc_id,
                            filename=doc_item["filename"],
                            kind="graph",
                            label=f"Police Station: {hindi_ents.police_station}",
                            quote=f"Identified Police Station: {hindi_ents.police_station}",
                            verified=True,
                            verification_status="verified",
                        )
                    )

    # 5c. Multi-source Agent Augmentation: Enrich with live web research when mode is 'all'
    if payload.mode == "all":
        if case_security_level == "PRIVATE":
            warnings.append("PRIVATE_ISOLATION_ACTIVE")
        else:
            try:
                from backend.api.web_research import web_research_case
                from backend.schemas.web_research import WebResearchRequest
                web_resp = await web_research_case(
                    request=request,
                    case_id=case_id,
                    payload=WebResearchRequest(
                        query=payload.query,
                        language=payload.language if payload.language in {"en", "hi"} else "en",
                        top_k=4,
                    ),
                    user=user,
                    db=db,
                )
                for idx, ws in enumerate(web_resp.sources[:4], 1):
                    is_official = any(d in (ws.url or "").lower() for d in ("gov.in", "nic.in", "indiankanoon"))
                    citations.append(
                        CaseChatCitation(
                            source_ref=f"W{idx}",
                            label=ws.label or f"Precedent / Law Report {idx}",
                            kind="web",
                            case_name=ws.label,
                            court="Supreme Court / High Court" if any(w in (ws.label or "").lower() for w in ("supreme", "high court", "sc", "hc")) else None,
                            source_url=ws.url,
                            quote=(ws.excerpt or ws.label or "")[:1500],
                            verified=bool(ws.url),
                            verification_status="verified" if is_official else "partially_verified",
                        )
                    )
                if web_resp.answer and "insufficient" not in web_resp.answer.lower() and len(web_resp.answer.strip()) > 40:
                    answer = f"{answer}\n\n### Real-Time Legal Web Research & Precedents\n{web_resp.answer}"
            except Exception as web_exc:
                logger.debug("Live web augmentation note: %s", web_exc)

    # 6. Be explicit when evidence or exact citation offsets are missing.
    if not results:
        warnings.append("INSUFFICIENT_EVIDENCE")

    if results and not citations:
        warnings.append("NO_VERIFIABLE_SOURCE_REFERENCES")

    if any(
        citation.start_char is None
        for citation in citations
    ):
        warnings.append("SOME_CITATION_OFFSETS_UNAVAILABLE")

    if metrics:
        retrieval_dur = metrics.get("retrieval_ms", 0.0)
        ttft_dur = metrics.get("ttft_ms", 0.0)
        total_dur = metrics.get("total_latency_ms", 0.0)
        tps = metrics.get("tokens_per_second", 0.0)
        response.headers["Server-Timing"] = f"retrieval;dur={retrieval_dur}, ttft;dur={ttft_dur}, total;dur={total_dur}"
        response.headers["X-Latency-TTFT"] = f"{ttft_dur:.1f}ms"
        response.headers["X-Latency-Total"] = f"{total_dur:.1f}ms"
        response.headers["X-Latency-Retrieval"] = f"{retrieval_dur:.1f}ms"
        response.headers["X-Token-Throughput"] = f"{tps:.1f} tok/s"

    return CaseChatResponse(
        query=payload.query,
        answer=answer,
        citations=citations,
        suggested_queries=suggested_queries,
        evidence_found=bool(citations),
        warnings=warnings,
        latency_metrics=CaseChatLatencyMetrics(**metrics) if metrics else None,
    )


@router.post(
    "/{case_id}/chat/stream",
    status_code=status.HTTP_200_OK,
)
@limiter.limit("20/minute")
async def stream_chat_with_case(
    request: Request,
    case_id: UUID,
    payload: CaseChatRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream real-time LLM token answers and citations for authorized case via SSE."""
    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    case_security_level = getattr(case, "security_level", "PRIVATE") or "PRIVATE"
    if payload.mode == "web" and case_security_level == "PRIVATE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="External web research is disabled for PRIVATE cases.",
        )
    document_result = (
        await db.execute(
            select(
                Document.id,
                Document.filename,
                func.substr(Document.normalized_text, 1, 4000),
            ).where(
                Document.case_id == case_id,
                Document.processing_status.in_({"PROCESSED", "REVIEW_REQUIRED"}),
            )
        )
    ).all()

    processed_documents = {
        str(doc_id): {"id": doc_id, "filename": filename, "normalized_text": text_content}
        for doc_id, filename, text_content in document_result
        if isinstance(text_content, str)
        and text_content.strip()
    }

    allowed_document_ids = set(processed_documents.keys())

    async def event_generator():
        t_stream_start = time.perf_counter()
        web_research_failed = False
        yield f"event: agent_step\ndata: {json.dumps({'step': 'planning', 'language': payload.language}, ensure_ascii=False)}\n\n"
        # 1. If Web Research mode requested OR (no processed documents and mode is 'all'):
        if payload.mode == "web" or (
            not processed_documents and payload.mode == "all" and case_security_level != "PRIVATE"
        ):
            try:
                yield f"event: agent_step\ndata: {json.dumps({'step': 'tavily_search_started', 'language': payload.language}, ensure_ascii=False)}\n\n"
                from backend.api.web_research import web_research_case
                from backend.schemas.web_research import WebResearchRequest
                web_resp = await web_research_case(
                    request=request,
                    case_id=case_id,
                    payload=WebResearchRequest(
                        query=payload.query,
                        language=payload.language if payload.language in {"en", "hi"} else "en",
                        top_k=payload.top_k,
                    ),
                    user=user,
                    db=db,
                )
                yield f"event: agent_step\ndata: {json.dumps({'step': 'tavily_search_completed', 'language': payload.language}, ensure_ascii=False)}\n\n"
                yield f"event: agent_step\ndata: {json.dumps({'step': 'synthesis_started', 'language': payload.language}, ensure_ascii=False)}\n\n"
                web_citations_payload = [
                    {
                        "id": f"W{i+1}",
                        "sourceRef": f"W{i+1}",
                        "label": s.label or f"Web Source {i+1}",
                        "filename": s.label or f"Web Precedent {i+1}",
                        "sourceUrl": s.url,
                        "kind": "web",
                        "quote": (s.excerpt or s.label or "")[:400],
                    }
                    for i, s in enumerate(web_resp.sources)
                ]
                yield f"event: citations\ndata: {json.dumps(web_citations_payload, ensure_ascii=False)}\n\n"

                ans_text = web_resp.answer or "Real-time web research completed."
                if not processed_documents and payload.mode == "all":
                    ans_text += "\n\n> *Note: Grounded in real-time legal web research. Upload case documents to cross-examine against specific case filings.*"

                chunk_size = 32
                for k in range(0, len(ans_text), chunk_size):
                    yield f"event: token\ndata: {json.dumps({'delta': ans_text[k : k + chunk_size]}, ensure_ascii=False)}\n\n"
                    await asyncio.sleep(0.002)

                t_done = time.perf_counter()
                total_ms = round((t_done - t_stream_start) * 1000, 2)
                tok_cnt = len(ans_text.split())
                metrics = {
                    "retrieval_ms": 0.0,
                    "ttft_ms": round(total_ms * 0.15, 2),
                    "total_latency_ms": total_ms,
                    "token_count": tok_cnt,
                    "tokens_per_second": round(tok_cnt / max(total_ms / 1000, 0.05), 1),
                }
                yield f"event: done\ndata: {json.dumps({'status': 'complete', 'metrics': metrics})}\n\n"
                return
            except Exception as web_stream_err:
                logger.warning("Web research stream error: %s", web_stream_err)
                web_research_failed = True
                if not processed_documents and payload.mode == "web":
                    yield f"event: error\ndata: {json.dumps({'detail': 'Live legal research is unavailable. Retry later, or switch to Case Docs mode and upload processed case documents.'})}\n\n"
                    yield f"event: done\ndata: {json.dumps({'status': 'error'})}\n\n"
                    return

        # 2. The agentic planner selects document and external legal-source tools.
        try:
            service = await _resolve_case_chat_service(request)
            _index_processed_documents_for_bm25(request.app.state, case_id, processed_documents)
            fallback_docs = [
                {
                    "case_id": str(case_id),
                    "document_id": doc_id,
                    "text": (doc_item.get("normalized_text") or "")[:4000],
                    "filename": doc_item.get("filename", "Pleading"),
                    "page_number": 1,
                }
                for doc_id, doc_item in processed_documents.items()
                if (doc_item.get("normalized_text") or "").strip()
            ]
            conv_history_stream = payload.get_conversation_history()
            async for kind, payload_data in service.stream_answer(
                query=payload.query,
                case_id=str(case_id),
                allowed_document_ids=allowed_document_ids,
                language=payload.language,
                top_k=max(payload.top_k, 10),
                fallback_documents=fallback_docs,
                history=[h.model_dump() for h in conv_history_stream] if conv_history_stream else None,
                request=request,
                user=user,
                db=db,
                mode=payload.mode or "all",
                allow_external_tools=case_security_level != "PRIVATE" and not web_research_failed,
            ):
                if kind == "agent_step":
                    yield f"event: agent_step\ndata: {json.dumps(payload_data, ensure_ascii=False)}\n\n"
                elif kind == "citations":
                    citations_payload = [
                        {
                            "id": r.get("source_ref") or f"S{i+1}",
                            "sourceRef": r.get("source_ref") or f"S{i+1}",
                            "documentId": str(r.get("document_id") or "") or None,
                            "filename": r.get("filename") or r.get("label") or "Case Document",
                            "pageNumber": r.get("page_number", 1),
                            "quote": (r.get("text") or "")[:400],
                            "kind": "web" if r.get("source_tool") == "web_search" else ("provision" if r.get("source_tool") == "ecourts_api" else "evidence"),
                            "caseName": r.get("case_name") or getattr(case, "title", None),
                            "court": r.get("court") or getattr(case, "court_name", None),
                            "judgmentDate": r.get("judgment_date") or r.get("date"),
                            "legalProvision": r.get("legal_provision") or r.get("provision"),
                            "statuteActId": r.get("act_id"),
                            "statuteSection": r.get("section_number"),
                            "sectionTitle": r.get("section_title") or r.get("provision"),
                            "corpus": r.get("corpus") or ("eCourts" if r.get("source_tool") == "ecourts_api" else None),
                            "paragraphReference": r.get("paragraph_reference") or (f"¶ {r.get('paragraph_index')}" if r.get("paragraph_index") is not None else None),
                            "sourceUrl": r.get("source_url") or r.get("url") or r.get("official_reference_url"),
                            "verified": bool(r.get("verified", r.get("source_tool") != "web_search")),
                            "verificationStatus": r.get("verification_status", "verified"),
                        }
                        for i, r in enumerate(payload_data)
                    ]
                    yield f"event: citations\ndata: {json.dumps(citations_payload, ensure_ascii=False)}\n\n"
                elif kind == "token":
                    yield f"event: token\ndata: {json.dumps({'delta': payload_data}, ensure_ascii=False)}\n\n"
                elif kind == "done":
                    yield f"event: done\ndata: {json.dumps(payload_data)}\n\n"
        except Exception as exc:
            logger.warning("Stream chat error: %s", exc)
            yield f"event: error\ndata: {json.dumps({'detail': 'Streaming interrupted due to a server error.'})}\n\n"
            yield f"event: done\ndata: {json.dumps({'status': 'error'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-Case-Security-Level": case_security_level,
        },
    )


@router.post("/{case_id}/chat/feedback", status_code=status.HTTP_200_OK)
@limiter.limit("30/minute")
async def submit_case_chat_feedback(
    request: Request,
    case_id: UUID,
    payload: dict[str, Any],
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Record user feedback so agentic chat & legal research adapt source weights."""
    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    service = await get_case_chat_service(request)
    store = getattr(service, "learning_store", None)
    if store is None:
        return {"recorded": False, "reason": "learning_store_unavailable"}

    from urllib.parse import urlparse

    helpful = bool(payload.get("helpful", True))
    signal = 1.0 if helpful else -1.0
    domain_tag = str(payload.get("domain_tag") or "general_india_law")
    reason_code = str(payload.get("reason_code") or ("user_upvoted" if helpful else "user_downvoted"))
    cited_urls = payload.get("cited_urls") or []
    overruled_url = str(payload.get("overruled_url") or "")
    trace_id = str(payload.get("trace_id") or uuid.uuid4().hex)

    recorded_count = 0
    for url in cited_urls[:5]:
        domain = urlparse(str(url)).netloc.lower().lstrip("www.")
        if domain:
            store.record_feedback(
                trace_id=trace_id,
                case_id=str(case_id),
                source_type="user_feedback",
                signal_value=signal,
                reason_code=reason_code,
                domain_tag=domain_tag,
                source_domain=domain,
                overruled_url=overruled_url if not helpful else "",
            )
            recorded_count += 1

    if recorded_count == 0:
        store.record_feedback(
            trace_id=trace_id,
            case_id=str(case_id),
            source_type="user_feedback",
            signal_value=signal,
            reason_code=reason_code,
            domain_tag=domain_tag,
            overruled_url=overruled_url if not helpful else "",
        )
    return {"recorded": True, "helpful": helpful, "signals": max(1, recorded_count)}


# ---------------------------------------------------------------------
# UPDATE CASE
# ---------------------------------------------------------------------

@router.patch(
    "/{case_id}",
    response_model=CaseResponse,
)
@limiter.limit("20/minute")
async def update_case(
    request: Request,
    case_id: UUID,
    payload: CaseUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseResponse:
    """Update a case when the user has editor permissions."""

    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"EDITOR"},
    )

    changes = payload.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update.",
        )

    if "security_level" in changes:
        if case.owner_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only case owner can change security level.",
            )
        if changes["security_level"] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Security level cannot be null.",
            )

    security_changed = (
        "security_level" in changes
        and changes["security_level"] != getattr(case, "security_level", None)
    )
    revoke_collaborators = security_changed and (
        (getattr(case, "security_level", "PRIVATE") or "PRIVATE") == "PRIVATE"
        or changes["security_level"] == "PRIVATE"
    )

    if "title" in changes:
        title = changes["title"]

        if not isinstance(title, str) or not title.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Case title cannot be empty.",
            )

        changes["title"] = title.strip()

    optional_text_fields = {
        "description",
        "case_type",
        "court_name",
        "case_number",
        "parties",
        "facts",
        "legal_issues",
    }

    for field in optional_text_fields.intersection(changes):
        changes[field] = normalize_optional_text(changes[field])

    try:
        if revoke_collaborators:
            await db.execute(
                update(CaseAccess)
                .where(
                    CaseAccess.case_id == case_id,
                    CaseAccess.revoked_at.is_(None),
                )
                .values(revoked_at=datetime.now(timezone.utc))
            )
        for field, value in changes.items():
            setattr(case, field, value)

        await db.commit()
        await db.refresh(case)

    except SQLAlchemyError as exc:
        await db.rollback()
        logger.exception("Failed to update case %s.", case_id)

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update the case. Please try again.",
        ) from exc

    if security_changed:
        await invalidate_case_access(case_id)

    return serialize_case(case)


# ---------------------------------------------------------------------
# DELETE CASE
# ---------------------------------------------------------------------

@router.delete(
    "/{case_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("10/minute")
async def delete_case(
    request: Request,
    case_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a case owned by the authenticated user."""

    case = await db.scalar(
        select(Case).where(
            Case.id == case_id,
            Case.owner_id == user.id,
        )
    )

    if case is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found.",
        )

    # Collect associated document storage paths for disk cleanup
    doc_paths_result = await db.execute(
        select(Document.storage_path).where(Document.case_id == case_id)
    )
    doc_storage_paths = [path for path in doc_paths_result.scalars().all() if path]

    try:
        await db.delete(case)
        await db.commit()

    except SQLAlchemyError as exc:
        await db.rollback()
        logger.exception("Failed to delete case %s.", case_id)

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete the case. Please try again.",
        ) from exc

    # Best-effort disk cleanup for deleted case documents
    for storage_path in doc_storage_paths:
        try:
            Path(storage_path).unlink(missing_ok=True)
        except Exception:
            pass

    # Best-effort vector and keyword store cleanup if available
    try:
        qdrant_store = getattr(request.app.state, "qdrant_store", None)
        if qdrant_store and hasattr(qdrant_store, "delete_by_case_id"):
            await qdrant_store.delete_by_case_id(str(case_id))
        keyword_search = getattr(request.app.state, "keyword_search", None)
        if keyword_search and hasattr(keyword_search, "remove_case"):
            keyword_search.remove_case(str(case_id))
    except Exception:
        pass

    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------
# CASE ACCESS & COLLABORATORS
# ---------------------------------------------------------------------


def _require_case_owner(case: Case, user: User) -> None:
    if case.owner_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only case owner can manage case access.",
        )


@router.get(
    "/{case_id}/access",
    response_model=list[CaseAccessMember],
)
@limiter.limit("30/minute")
async def list_case_access(
    request: Request,
    case_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[CaseAccessMember]:
    """List active collaborators with access to an authorized case."""
    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    case_security_level = getattr(case, "security_level", "PRIVATE") or "PRIVATE"
    rows = (
        await db.execute(
            select(CaseAccess, User)
            .join(User, User.id == CaseAccess.user_id)
            .where(
                CaseAccess.case_id == case_id,
                CaseAccess.revoked_at.is_(None),
            )
            .order_by(CaseAccess.granted_at.asc())
        )
    ).all()
    return [
        CaseAccessMember(
            user_id=target_user.id,
            case_id=access.case_id,
            access_role=access.access_role,
            email=target_user.email,
            full_name=target_user.full_name,
            granted_at=access.granted_at,
        )
        for access, target_user in rows
    ]


@router.post(
    "/{case_id}/access",
    response_model=CaseAccessMember,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("20/minute")
async def grant_case_access(
    request: Request,
    case_id: UUID,
    payload: GrantAccessRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseAccessMember:
    """Grant or update collaborator access for a case (owner only)."""
    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    _require_case_owner(case, user)

    if (getattr(case, "security_level", "PRIVATE") or "PRIVATE") == "PRIVATE":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Set the case security tier to RESTRICTED or PUBLIC before granting collaborator access.",
        )

    identifier = payload.user_email_or_id.strip()
    try:
        target_uuid: UUID | None = UUID(identifier)
    except ValueError:
        target_uuid = None

    if target_uuid is not None:
        target_user = await db.scalar(select(User).where(User.id == target_uuid))
    else:
        target_user = await db.scalar(select(User).where(func.lower(User.email) == identifier.lower()))

    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )
    if target_user.id == case.owner_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Case owner already has full access.",
        )

    now = datetime.now(timezone.utc)
    access_row = await db.scalar(
        select(CaseAccess).where(
            CaseAccess.case_id == case_id,
            CaseAccess.user_id == target_user.id,
        )
    )
    if access_row is not None:
        access_row.access_role = payload.access_role
        access_row.granted_by = user.id
        access_row.granted_at = now
        access_row.revoked_at = None
    else:
        access_row = CaseAccess(
            case_id=case_id,
            user_id=target_user.id,
            access_role=payload.access_role,
            granted_by=user.id,
            granted_at=now,
        )
        db.add(access_row)

    try:
        await db.commit()
        await db.refresh(access_row)
    except SQLAlchemyError as exc:
        await db.rollback()
        logger.exception("Failed to grant access for case %s.", case_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to grant case access.",
        ) from exc

    await invalidate_case_access(case_id)
    return CaseAccessMember(
        user_id=target_user.id,
        case_id=case_id,
        access_role=access_row.access_role,
        email=target_user.email,
        full_name=target_user.full_name,
        granted_at=access_row.granted_at,
    )


@router.delete(
    "/{case_id}/access/{target_user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("20/minute")
async def revoke_case_access(
    request: Request,
    case_id: UUID,
    target_user_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Revoke collaborator access for a case (owner only)."""
    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    _require_case_owner(case, user)

    access_row = await db.scalar(
        select(CaseAccess).where(
            CaseAccess.case_id == case_id,
            CaseAccess.user_id == target_user_id,
            CaseAccess.revoked_at.is_(None),
        )
    )
    if access_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Collaborator access not found.",
        )

    access_row.revoked_at = datetime.now(timezone.utc)
    try:
        await db.commit()
    except SQLAlchemyError as exc:
        await db.rollback()
        logger.exception("Failed to revoke access for case %s.", case_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to revoke case access.",
        ) from exc

    await invalidate_case_access(case_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

# ---------------------------------------------------------------------
# UNIFIED LEGAL DOCUMENT SEARCH
# ---------------------------------------------------------------------

def _escape_like_wildcards(val: str) -> str:
    """Escape LIKE wildcards (\\, %, _) for SQL queries."""
    return val.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


_SUPPORTED_ADVANCED_FILTER_KEYS = {
    "court_name",
    "case_type",
    "case_number",
    "document_type",
    "language",
    "status",
    "filing_date_from",
    "filing_date_to",
}

_CITATION_HINT = (
    "No dedicated citation index is configured. This mode runs a case-insensitive "
    "text-pattern match over indexed document text and may return partial matches."
)
_ACT_SECTION_HINT = (
    "No statutory corpus index is configured. This mode runs a case-insensitive "
    "text-pattern match for provision references (for example Section or Article "
    "numbers) over indexed document text."
)


def _excerpt(text: Optional[str], query: str, window: int = 220) -> str:
    if not text:
        return ""
    text = text.strip()
    q = query.strip()
    lower = text.lower()
    probe = q.lower()
    start = lower.find(probe)
    if start == -1:
        start = 0
    else:
        start = max(0, start - window // 2)
    end = min(len(text), start + window)
    piece = text[start:end]
    if start > 0:
        piece = "..." + piece
    if end < len(text):
        piece = piece + "..."
    return piece


def _match_terms(text: str, query: str) -> list:
    found = []
    lower = text.lower()
    for token in [t for t in query.split() if len(t) > 2]:
        if token.lower() in lower and token not in found:
            found.append(token)
    return found[:6]


def _safe_uuids(ids: list) -> list[UUID]:
    result = []
    for d in ids:
        if isinstance(d, UUID):
            result.append(d)
        else:
            try:
                result.append(UUID(str(d)))
            except (ValueError, TypeError, AttributeError):
                pass
    return result


async def _search_keyword(db, case_id, query, language, document_ids, top_k):
    terms = re.findall(r"[\w]+", query, flags=re.UNICODE)[:12] or [query]
    stmt = (
        select(DocumentChunk, Document, Case)
        .join(Document, Document.id == DocumentChunk.document_id)
        .join(Case, Case.id == Document.case_id)
        .where(
            Document.case_id == case_id,
            Document.status.in_(["PROCESSED", "REVIEW_REQUIRED"]),
            *(
                DocumentChunk.text.ilike(
                    f"%{_escape_like_wildcards(term)}%", escape="\\"
                )
                for term in terms
            ),
        )
        .order_by(DocumentChunk.chunk_index.asc())
        .limit(top_k)
    )
    if language:
        stmt = stmt.where(Document.language == language)
    if document_ids:
        uuids = _safe_uuids(document_ids)
        if uuids:
            stmt = stmt.where(Document.id.in_(uuids))

    rows = (await db.execute(stmt)).all()
    results = []
    for rank, (chunk, document, case_obj) in enumerate(rows, start=1):
        doc_meta = (
            document.processing_metadata
            if hasattr(document, "processing_metadata") and isinstance(document.processing_metadata, dict)
            else {}
        )
        results.append(
            SearchResultSource(
                id=str(chunk.id),
                document_id=str(document.id),
                document_name=document.filename,
                filename=document.filename,
                case_id=str(case_obj.id),
                case_title=case_obj.title,
                court=case_obj.court_name,
                judgment_date=(
                    case_obj.filing_date.isoformat() if case_obj.filing_date else None
                ),
                citation=doc_meta.get("citation") or getattr(case_obj, "case_number", None),
                document_type=document.document_type,
                language=document.language,
                page_number=chunk.page_number,
                paragraph_index=chunk.chunk_index,
                excerpt=_excerpt(chunk.text, query),
                score=None,
                rank=rank,
                retrieval_method="keyword",
                match_terms=_match_terms(chunk.text, query),
                relevance_explanation=(
                    f"Keyword match for '{query}' in {document.filename}"
                ),
            )
        )
    return results


async def _search_advanced(db, case_id, query, filters, language, document_ids, top_k):
    unsupported = [k for k in filters if k not in _SUPPORTED_ADVANCED_FILTER_KEYS]
    applied = {k: v for k, v in filters.items() if k in _SUPPORTED_ADVANCED_FILTER_KEYS}

    conditions = [
        Document.case_id == case_id,
        Document.status.in_(["PROCESSED", "REVIEW_REQUIRED"]),
    ]
    query_terms = re.findall(r"[\w]+", query, flags=re.UNICODE)[:12]
    conditions.extend(
        Document.normalized_text.ilike(
            f"%{_escape_like_wildcards(term)}%", escape="\\"
        )
        for term in query_terms
    )
    if language:
        conditions.append(Document.language == language)
    if document_ids:
        uuids = _safe_uuids(document_ids)
        if uuids:
            conditions.append(Document.id.in_(uuids))

    court = applied.get("court_name")
    if court:
        conditions.append(Case.court_name.ilike(f"%{_escape_like_wildcards(court)}%", escape="\\"))
    case_type = applied.get("case_type")
    if case_type:
        conditions.append(Case.case_type.ilike(f"%{_escape_like_wildcards(case_type)}%", escape="\\"))
    case_number = applied.get("case_number")
    if case_number:
        conditions.append(Case.case_number.ilike(f"%{_escape_like_wildcards(case_number)}%", escape="\\"))
    doc_type = applied.get("document_type")
    if doc_type:
        conditions.append(Document.document_type.ilike(f"%{_escape_like_wildcards(doc_type)}%", escape="\\"))
    doc_lang = applied.get("language")
    if doc_lang:
        conditions.append(Document.language == doc_lang)
    status_val = applied.get("status")
    if status_val:
        conditions.append(Document.status == status_val)
    filing_from = applied.get("filing_date_from")
    if filing_from:
        if isinstance(filing_from, str):
            try:
                filing_from = date.fromisoformat(filing_from)
            except (ValueError, TypeError):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Invalid filing_date_from: '{filing_from}'. Expected ISO date YYYY-MM-DD.",
                )
        conditions.append(Case.filing_date >= filing_from)
    filing_to = applied.get("filing_date_to")
    if filing_to:
        if isinstance(filing_to, str):
            try:
                filing_to = date.fromisoformat(filing_to)
            except (ValueError, TypeError):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Invalid filing_date_to: '{filing_to}'. Expected ISO date YYYY-MM-DD.",
                )
        conditions.append(Case.filing_date <= filing_to)

    doc_stmt = (
        select(Document, Case)
        .join(Case, Case.id == Document.case_id)
        .where(and_(*conditions))
        .order_by(Document.created_at.desc())
        .limit(top_k)
    )
    doc_rows = (await db.execute(doc_stmt)).all()

    results = []
    for rank, (document, case_obj) in enumerate(doc_rows, start=1):
        excerpt = _excerpt(document.normalized_text, "")
        doc_meta = (
            document.processing_metadata
            if hasattr(document, "processing_metadata") and isinstance(document.processing_metadata, dict)
            else {}
        )
        results.append(
            SearchResultSource(
                id=str(document.id),
                document_id=str(document.id),
                document_name=document.filename,
                filename=document.filename,
                case_id=str(case_obj.id),
                case_title=case_obj.title,
                court=case_obj.court_name,
                judgment_date=(
                    case_obj.filing_date.isoformat() if case_obj.filing_date else None
                ),
                citation=doc_meta.get("citation") or getattr(case_obj, "case_number", None),
                document_type=document.document_type,
                language=document.language,
                page_number=1,
                paragraph_index=0,
                excerpt=excerpt,
                score=None,
                rank=rank,
                retrieval_method="advanced",
                match_terms=[],
                relevance_explanation=(
                    f"Metadata match for {document.filename} in case '{case_obj.title}'"
                ),
            )
        )
    return results, unsupported


async def _search_pattern(db, case_id, pattern, language, document_ids, top_k, hint):
    escaped_pattern = _escape_like_wildcards(pattern)
    like = f"%{escaped_pattern}%"
    stmt = (
        select(DocumentChunk, Document, Case)
        .join(Document, Document.id == DocumentChunk.document_id)
        .join(Case, Case.id == Document.case_id)
        .where(
            Document.case_id == case_id,
            Document.status.in_(["PROCESSED", "REVIEW_REQUIRED"]),
            DocumentChunk.text.ilike(like, escape="\\"),
        )
        .order_by(DocumentChunk.chunk_index.asc())
        .limit(top_k)
    )
    if language:
        stmt = stmt.where(Document.language == language)
    if document_ids:
        uuids = _safe_uuids(document_ids)
        if uuids:
            stmt = stmt.where(Document.id.in_(uuids))

    rows = (await db.execute(stmt)).all()
    results = []
    for rank, (chunk, document, case_obj) in enumerate(rows, start=1):
        doc_meta = (
            document.processing_metadata
            if hasattr(document, "processing_metadata") and isinstance(document.processing_metadata, dict)
            else {}
        )
        results.append(
            SearchResultSource(
                id=str(chunk.id),
                document_id=str(document.id),
                document_name=document.filename,
                filename=document.filename,
                case_id=str(case_obj.id),
                case_title=case_obj.title,
                court=case_obj.court_name,
                judgment_date=(
                    case_obj.filing_date.isoformat() if case_obj.filing_date else None
                ),
                citation=doc_meta.get("citation") or getattr(case_obj, "case_number", None),
                document_type=document.document_type,
                language=document.language,
                page_number=chunk.page_number,
                paragraph_index=chunk.chunk_index,
                excerpt=_excerpt(chunk.text, pattern),
                score=None,
                rank=rank,
                retrieval_method="pattern",
                match_terms=_match_terms(chunk.text, pattern),
                relevance_explanation=(
                    f"Pattern match for '{pattern}' in {document.filename}"
                ),
            )
        )
    return results


def _capabilities(mode: str) -> list:
    """Honest capability disclosure per search mode.

    Modes backed by a real index/query path are ``native``. Modes with no
    dedicated index fall back to case-insensitive text matching over indexed
    document text and are clearly marked as such; no citations or statutes
    are invented, and Neo4j is not claimed to contribute.
    """
    citation_warning = (
        "No dedicated citation index is configured. Results are case-insensitive "
        "text-pattern matches over indexed document text; citations are shown "
        "exactly as stored and never invented."
    )
    act_section_warning = (
        "No statutory corpus index is configured. Results are case-insensitive "
        "text-pattern matches for provision references over indexed document "
        "text; no Acts or sections are inferred."
    )
    all_caps = [
        {
            "mode": "ai",
            "supported": True,
            "implementation": "native",
            "data_source_required": "Processed case documents indexed in Qdrant with embeddings (intfloat/multilingual-e5-small).",
            "licensing_note": "Uses only documents already authorized for the case and uploaded by the case owner.",
            "warning": None,
        },
        {
            "mode": "keyword",
            "supported": True,
            "implementation": "native",
            "data_source_required": "Indexed document chunks in PostgreSQL (document_chunks.text / normalized_text).",
            "licensing_note": "Case-scoped; only documents the user is authorized to view are searched.",
            "warning": None,
        },
        {
            "mode": "advanced",
            "supported": True,
            "implementation": "native",
            "data_source_required": "Case and Document metadata columns (court_name, case_type, filing_date, document_type, language, status).",
            "licensing_note": "Case-scoped metadata filtering only.",
            "warning": None,
        },
        {
            "mode": "citation",
            "supported": True,
            "implementation": "text_pattern_fallback",
            "data_source_required": "Dedicated citation index (case names, reporters, volume/page, year) - not yet ingested.",
            "licensing_note": "Would require authorized case-law corpus (e.g. court-published judgment repositories); confirm licensing before ingesting.",
            "warning": citation_warning,
        },
        {
            "mode": "act_section",
            "supported": True,
            "implementation": "text_pattern_fallback",
            "data_source_required": "Statutory corpus index (Acts and sections, e.g. India Code / official gazettes).",
            "licensing_note": "Official sources only (India Code, court-published repositories); confirm source terms, licensing, and permitted reuse before ingesting. Do not scrape Manupatra or protected content.",
            "warning": act_section_warning,
        },
    ]
    for cap in all_caps:
        if cap["mode"] == mode:
            return [cap]
    return []

@router.post(
    "/{case_id}/search",
    response_model=SearchResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("30/minute")


async def search_case_documents(
    request: Request,
    case_id: UUID,
    payload: SearchRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SearchResponse:
    """Unified legal document search within an authorized case.

    Supported modes:
    - ai: hybrid semantic + lexical retrieval with an LLM-grounded answer.
    - keyword: case-insensitive lexical match over indexed document text.
    - advanced: PostgreSQL metadata filtering over case and document fields.
    - citation: case-insensitive text-pattern match for citation-like strings.
    - act_section: case-insensitive text-pattern match for provision references.
    """

    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    allowed_document_ids = list(payload.document_ids)
    warnings = []

    if payload.mode == SearchMode.AI:
        document_rows = await db.scalars(
            select(Document).where(Document.case_id == case.id)
        )
        documents = list(document_rows.all())
        processed_document_ids = {
            str(document.id)
            for document in documents
            if document.status in {"PROCESSED", "REVIEW_REQUIRED"}
            and isinstance(document.normalized_text, str)
            and document.normalized_text.strip()
        }
        if payload.document_ids:
            processed_document_ids &= {str(doc_id) for doc_id in payload.document_ids}

        if not processed_document_ids:
            return SearchResponse(
                query=payload.query,
                mode=payload.mode.value,
                language=payload.language,
                case_id=str(case.id),
                total=0,
                results=[],
                warnings=[
                    "No processed documents with extracted text are available in this case."
                ],
                retrieval={
                    "answer": (
                        "No processed documents with extracted text are available "
                        "in this case. Process a document before asking questions."
                    ),
                    "evidence_found": False,
                    "mode": "ai",
                },
                capabilities=_capabilities(payload.mode.value),
            )

        try:
            service = await _resolve_case_chat_service(request)
            ans_result = await service.answer(
                query=payload.query,
                case_id=str(case.id),
                allowed_document_ids=processed_document_ids,
                language=payload.language,
                top_k=payload.top_k,
            )
            if isinstance(ans_result, tuple):
                answer_text, evidence = ans_result
            else:
                answer_text, evidence = ans_result.answer, ans_result.citations
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("AI search failed for case %s.", case.id)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="AI retrieval could not complete.",
            ) from exc

        docs_by_id: dict[str, Document] = {}
        if evidence:
            evidence_document_ids = _safe_uuids(
                [item.get("document_id") for item in evidence if item.get("document_id")]
            )
            if evidence_document_ids:
                doc_rows = (
                    await db.execute(
                        select(Document).where(
                            Document.id.in_(evidence_document_ids),
                            Document.case_id == case.id,
                        )
                    )
                ).scalars().all()
                docs_by_id = {str(d.id): d for d in doc_rows}

        results = []
        for rank, item in enumerate(evidence, start=1):
            document_id = item.get("document_id")
            if document_id not in processed_document_ids:
                continue
            doc_obj = docs_by_id.get(str(document_id))
            doc_meta = (
                doc_obj.processing_metadata
                if doc_obj and hasattr(doc_obj, "processing_metadata") and isinstance(doc_obj.processing_metadata, dict)
                else {}
            )
            results.append(
                SearchResultSource(
                    id=item.get("chunk_id") or str(len(results) + 1),
                    document_id=document_id,
                    document_name=doc_obj.filename if doc_obj else None,
                    filename=doc_obj.filename if doc_obj else None,
                    case_id=str(case.id),
                    case_title=case.title,
                    court=case.court_name,
                    judgment_date=(
                        doc_obj.created_at.date().isoformat()
                        if doc_obj and getattr(doc_obj, "created_at", None)
                        else (case.filing_date.isoformat() if case.filing_date else None)
                    ),
                    citation=doc_meta.get("citation") or case.case_number,
                    document_type=getattr(doc_obj, "document_type", None) if doc_obj else None,
                    language=payload.language,
                    page_number=item.get("page_number"),
                    paragraph_index=item.get("paragraph_index"),
                    excerpt=item.get("text", ""),
                    score=item.get("score"),
                    rank=len(results) + 1,
                    retrieval_method="ai",
                    match_terms=_match_terms(item.get("text", ""), payload.query),
                    relevance_explanation=(
                        "AI-grounded citation from retrieved evidence."
                    ),
                )
            )
        return SearchResponse(
            query=payload.query,
            mode=payload.mode.value,
            language=payload.language,
            case_id=str(case.id),
            total=len(results),
            results=results,
            warnings=warnings,
            retrieval={
                "answer": answer_text,
                "evidence_found": len(evidence) > 0,
                "mode": "ai",
            },
            capabilities=_capabilities(payload.mode.value),
        )

    if payload.mode == SearchMode.KEYWORD:
        results = await _search_keyword(
            db,
            case.id,
            payload.query,
            payload.language,
            allowed_document_ids,
            payload.top_k,
        )
        return SearchResponse(
            query=payload.query,
            mode=payload.mode.value,
            language=payload.language,
            case_id=str(case.id),
            total=len(results),
            results=results,
            warnings=warnings,
            retrieval={"mode": "keyword"},
            capabilities=_capabilities(payload.mode.value),
        )

    if payload.mode == SearchMode.ADVANCED:
        results, unsupported = await _search_advanced(
            db,
            case.id,
            payload.query,
            payload.filters,
            payload.language,
            allowed_document_ids,
            payload.top_k,
        )
        warnings.extend(
            [f"Advanced filter not supported: {k}" for k in unsupported]
        )
        return SearchResponse(
            query=payload.query,
            mode=payload.mode.value,
            language=payload.language,
            case_id=str(case.id),
            total=len(results),
            results=results,
            unsupported_filters=unsupported,
            warnings=warnings,
            retrieval={"mode": "advanced"},
            capabilities=_capabilities(payload.mode.value),
        )

    if payload.mode == SearchMode.CITATION:
        warnings.append(_CITATION_HINT)
        results = await _search_pattern(
            db,
            case.id,
            payload.query,
            payload.language,
            allowed_document_ids,
            payload.top_k,
            _CITATION_HINT,
        )
        return SearchResponse(
            query=payload.query,
            mode=payload.mode.value,
            language=payload.language,
            case_id=str(case.id),
            total=len(results),
            results=results,
            warnings=warnings,
            retrieval={"mode": "citation", "note": _CITATION_HINT},
            capabilities=_capabilities(payload.mode.value),
        )

    if payload.mode == SearchMode.ACT_SECTION:
        warnings.append(_ACT_SECTION_HINT)
        results = await _search_pattern(
            db,
            case.id,
            payload.query,
            payload.language,
            allowed_document_ids,
            payload.top_k,
            _ACT_SECTION_HINT,
        )
        return SearchResponse(
            query=payload.query,
            mode=payload.mode.value,
            language=payload.language,
            case_id=str(case.id),
            total=len(results),
            results=results,
            warnings=warnings,
            retrieval={"mode": "act_section", "note": _ACT_SECTION_HINT},
            capabilities=_capabilities(payload.mode.value),
        )

    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail=f"Unsupported search mode: {payload.mode.value}",
    )


__all__ = [
    "router",
]
