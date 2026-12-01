"""Authenticated API for legal research.

The endpoint exposes Khoj. It answers a legal question from the
documents of an authorized case, and it reports the sources the answer
rests on.

The sources are reported as unverified. The research agent does not
check a passage against the document it came from, so the answer says
what the evidence shows and leaves the checking to the citation
verification agent.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agents.case_retrieval.agent import MilaanAgent
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.legal_research.agent import Khoj
from backend.agents.schemas import AgentInput
from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import CourtroomSession, Document, User
from backend.database.session import get_db
from backend.services.courtroom_audit import add_courtroom_audit_event
from backend.schemas.legal_research import (
    LegalResearchRequest,
    LegalResearchResponse,
    ResearchSourceResponse,
)
from backend.services.ecourts_factory import get_ecourts_client
from backend.services.legal_research_factory import get_legal_research_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cases",
    tags=["Legal Research"],
)

STATUS_BY_ERROR_KIND: Dict[str, int] = {
    "invalid_request": status.HTTP_422_UNPROCESSABLE_CONTENT,
    "unauthorized": status.HTTP_403_FORBIDDEN,
    "service_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
    "retrieval_unavailable": status.HTTP_502_BAD_GATEWAY,
    "generation_failed": status.HTTP_502_BAD_GATEWAY,
}

DETAIL_BY_ERROR_KIND: Dict[str, str] = {
    "invalid_request": "The research request could not be accepted.",
    "unauthorized": (
        "A requested document is outside the authorized scope of this "
        "case."
    ),
    "service_unavailable": (
        "Legal document retrieval is not available on this server."
    ),
    "retrieval_unavailable": (
        "The legal documents could not be retrieved for this question."
    ),
    "generation_failed": (
        "The research answer could not be written from the retrieved "
        "evidence."
    ),
}

DEFAULT_ERROR_STATUS = status.HTTP_502_BAD_GATEWAY


@router.post(
    "/{case_id}/research",
    response_model=LegalResearchResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def research_case(
    request: Request,
    case_id: UUID,
    payload: LegalResearchRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalResearchResponse:
    """Answer a legal question from the documents of an authorized case."""

    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    if payload.courtroom_session_id is not None:
        session = await db.scalar(
            select(CourtroomSession).where(
                CourtroomSession.id == payload.courtroom_session_id,
                CourtroomSession.case_id == case_id,
                CourtroomSession.user_id == user.id,
            )
        )
        if session is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The courtroom session was not found in this case.",
            )

    document_result = await db.scalars(
        select(Document).where(Document.case_id == case_id)
    )

    documents = [
        document
        for document in document_result.all()
        if document.status in {"PROCESSED", "REVIEW_REQUIRED"}
        and isinstance(document.normalized_text, str)
        and document.normalized_text.strip()
    ]

    if not documents:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "No processed documents with extracted text are available "
                "in this case. Process a document before researching."
            ),
        )

    authorized_ids = {str(document.id) for document in documents}

    selected = authorized_ids

    if payload.document_ids:
        requested = set(payload.document_ids)

        outside = requested - authorized_ids

        if outside:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "A requested document is outside the authorized scope "
                    "of this case."
                ),
            )

        selected = requested

    try:
        research_service = await get_legal_research_service(request)

    except HTTPException:
        raise

    except Exception as exc:  # noqa: BLE001 - reported to the caller
        logger.exception("The legal research service could not be created.")

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Legal document retrieval is currently unavailable.",
        ) from exc

    try:
        llm = _get_llm()

    except Exception as exc:  # noqa: BLE001 - reported to the caller
        logger.warning("The language model is not configured.")

        llm = None

    # The case retrieval agent is optional. When the court register is
    # switched off or unreachable, the research still answers from the
    # documents of the case and says so in its warnings.
    try:
        ecourts_service = get_ecourts_client(request)
        case_retrieval_agent = MilaanAgent()

    except Exception:  # noqa: BLE001 - the research continues without it
        logger.warning("The court register is not available on this server.")

        ecourts_service = None
        case_retrieval_agent = None

    context = AgentContext(
        user_id=str(user.id),
        case_id=str(case_id),
        authorized_document_ids=authorized_ids,
        db=db,
        llm=llm,
        legal_research_service=research_service,
        ecourts_service=ecourts_service,
        case_retrieval_agent=case_retrieval_agent,
    )

    research_request_id = uuid.uuid4().hex
    agent_input = AgentInput(
        request_id=research_request_id,
        workflow_id=uuid.uuid4().hex,
        case_id=str(case_id),
        document_ids=sorted(selected),
        query=payload.query,
        language=payload.language,
        authorized_context={
            "filters": payload.filters,
            "top_k": payload.top_k,
        },
    )

    try:
        from backend.agents.registry import get_agent

        research_agent = get_agent("legal_research")
    except Exception:
        research_agent = Khoj()

    result = await research_agent.execute(
        agent_input,
        trace_id=agent_input.request_id,
        context=context,
    )

    if payload.courtroom_session_id is not None:
        structured_for_audit = dict(result.structured_data or {})
        retrieval_for_audit = dict(structured_for_audit.get("retrieval") or {})
        retrieval_sources = dict(retrieval_for_audit.get("sources") or {})
        add_courtroom_audit_event(
            db,
            user_id=user.id,
            case_id=case_id,
            session_id=payload.courtroom_session_id,
            action="courtroom_research",
            status=("failed" if result.status == AgentStatus.FAILED else "completed"),
            detail={
                "research_request_id": research_request_id,
                "evidence_count": len(result.evidence),
                "graph_count": retrieval_sources.get("knowledge_graph", 0),
                "retrieval_method": retrieval_for_audit.get("method", "unknown"),
                "outcome": structured_for_audit.get("outcome", "unknown"),
                "language": structured_for_audit.get("language", payload.language),
            },
        )
        await db.commit()

    if result.status == AgentStatus.FAILED:
        _raise_for_failure(result)

    structured: Dict[str, Any] = dict(result.structured_data or {})

    sections: Dict[str, Any] = dict(structured.get("sections") or {})

    sources = [
        _source_response(citation)
        for citation in result.citations
    ]

    return LegalResearchResponse(
        case_id=str(case_id),
        courtroom_session_id=(
            str(payload.courtroom_session_id)
            if payload.courtroom_session_id is not None
            else None
        ),
        request_id=research_request_id,
        query=payload.query,
        language=str(structured.get("language") or payload.language),
        status=result.status.value,
        outcome=str(structured.get("outcome") or "answered"),
        user_message=structured.get("user_message"),
        answer=result.answer,
        short_answer=sections.get("short_answer"),
        legal_principles=sections.get("legal_principles"),
        supporting_sources=sections.get("supporting_sources"),
        conflicts_and_gaps=sections.get("conflicts_and_gaps"),
        limitations=sections.get("limitations"),
        sources=sources,
        verified_citations=list(structured.get("verified_citations") or []),
        statutory_crosswalk=list(structured.get("statutory_crosswalk") or []),
        evidence_count=len(result.evidence),
        retrieval=dict(structured.get("retrieval") or {}),
        warnings=list(result.warnings),
    )


def _get_llm() -> Any:
    """Return the configured language model.

    The model is created lazily so an unavailable provider surfaces as a
    limitation of the result instead of at import time.
    """

    from backend.rag.llm.llm_factory import LLMFactory

    return LLMFactory.create()


def _source_response(citation: Any) -> ResearchSourceResponse:
    """Convert a citation into the source the browser renders."""

    return ResearchSourceResponse(
        id=citation.citation_id,
        label=citation.source_ref or citation.citation_id,
        kind=(
            "similar_judgment"
            if citation.source_type.value == "retrieved_judgment"
            else "case_document"
        ),
        document_id=citation.document_id,
        page=citation.page_number,
        excerpt=citation.passage or "",
        url=citation.source_url,
        retrieval_method=citation.retrieval_method,
        linked_entities=citation.linked_entities,
        status=citation.status.value,
        support_status=citation.support_status.value,
        reason=citation.reason,
    )


def _raise_for_failure(result: Any) -> None:
    """Turn a failed agent result into the matching HTTP error."""

    structured = dict(getattr(result, "structured_data", {}) or {})

    error_kind = str(structured.get("error_kind") or "generation_failed")
    message = str(
        structured.get("error")
        or "The research request could not be completed."
    )

    status_code = STATUS_BY_ERROR_KIND.get(error_kind, DEFAULT_ERROR_STATUS)
    detail = DETAIL_BY_ERROR_KIND.get(
        error_kind,
        "The research request could not be completed.",
    )

    logger.warning("The research request failed: %s", error_kind)

    raise HTTPException(status_code=status_code, detail=detail)


__all__ = ["router"]
