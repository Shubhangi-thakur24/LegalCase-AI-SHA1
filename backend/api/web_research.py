"""Authenticated API for live web research.

Exposes the WebResearchOrchestrator. It answers a legal question using
local RAG, live web search, or both, and reports the sources and
verification status behind the answer.

The endpoint follows the same auth/permission pattern as the existing
legal research endpoint.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)

from backend.agents.context import AgentContext
from backend.agents.legal_research.agent import Khoj
from backend.agents.schemas import AgentInput
from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import Document, User
from backend.database.session import get_db
from backend.services.legal_research_factory import get_legal_research_service
from backend.web_research.bootstrap import build_registry
from backend.web_research.orchestrator import WebResearchOrchestrator
from backend.web_research.synthesizer import WebSynthesizer
from backend.web_research.validator import CitationValidator
from backend.schemas.web_research import (
    WebResearchRequest,
    WebResearchResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cases",
    tags=["Web Research"],
)

STATUS_BY_ERROR_KIND: Dict[str, int] = {
    "invalid_request": status.HTTP_422_UNPROCESSABLE_CONTENT,
    "unauthorized": status.HTTP_403_FORBIDDEN,
    "service_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
    "retrieval_unavailable": status.HTTP_502_BAD_GATEWAY,
    "generation_failed": status.HTTP_502_BAD_GATEWAY,
}

DEFAULT_ERROR_STATUS = status.HTTP_502_BAD_GATEWAY


def _structs_get(
    data: Dict[str, Any], key: str, default: Any = None
) -> Any:
    """Safely get a dict value."""

    return (data or {}).get(key, default)


_CACHED_REGISTRY: Optional[ConnectorRegistry] = None


def get_cached_registry() -> ConnectorRegistry:
    global _CACHED_REGISTRY
    if _CACHED_REGISTRY is None:
        _CACHED_REGISTRY = build_registry()
    return _CACHED_REGISTRY


@router.post(
    "/{case_id}/web-research",
    response_model=WebResearchResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def web_research_case(
    request: Request,
    case_id: UUID,
    payload: WebResearchRequest,
    user: User = Depends(get_current_user),
    db=Depends(get_db),
) -> WebResearchResponse:
    """Answer a legal question using local RAG and/or live web research."""

    case_uuid = UUID(str(case_id)) if not isinstance(case_id, UUID) else case_id

    await get_authorized_case(
        case_id=case_uuid,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    document_result = await db.scalars(
        __import__("sqlalchemy", fromlist=["select"]).select(Document).where(
            Document.case_id == case_uuid
        )
    )

    documents = [
        document
        for document in document_result.all()
        if document.status in {"PROCESSED", "REVIEW_REQUIRED"}
        and isinstance(getattr(document, "normalized_text", None), str)
        and document.normalized_text.strip()
    ]

    authorized_ids = {str(document.id) for document in documents}

    selected = authorized_ids
    if payload.document_ids:
        requested = set(str(d) for d in payload.document_ids)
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
        research_service = get_legal_research_service(request)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("The legal research service could not be created.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Legal document retrieval is currently unavailable.",
        ) from exc

    try:
        from backend.rag.llm.llm_factory import LLMFactory

        llm = LLMFactory.create()
    except Exception as exc:  # noqa: BLE001
        logger.warning("The language model is not configured: %s", exc)
        llm = None

    registry = get_cached_registry()
    validator = CitationValidator(registry)

    khoj = Khoj(
        llm=llm,
        research_service=research_service,
    )

    orchestrator = WebResearchOrchestrator(
        connector_registry=registry,
        validator=validator,
        khoj_agent=khoj,
        llm=llm,
    )

    context = AgentContext(
        user_id=str(user.id),
        case_id=str(case_id),
        authorized_document_ids=authorized_ids,
        db=db,
        llm=llm,
        legal_research_service=research_service,
        web_research_service=orchestrator,
        options={"top_k": payload.top_k, "language": payload.language},
    )

    research_request_id = uuid.uuid4().hex
    agent_input = AgentInput(
        request_id=research_request_id,
        workflow_id=uuid.uuid4().hex,
        case_id=case_id,
        document_ids=sorted(selected),
        query=payload.query,
        language=payload.language,
        authorized_context={
            "filters": payload.filters,
            "top_k": payload.top_k,
        },
    )

    result = await orchestrator.execute(
        agent_input,
        trace_id=agent_input.request_id,
        context=context,
    )

    if result.status.value == "failed":
        structured = dict(getattr(result, "structured_data", {}) or {})
        message = str(
            structured.get("error")
            or "The web research request could not be completed."
        )
        logger.warning("The web research request failed: %s", message)
        raise HTTPException(
            status_code=DEFAULT_ERROR_STATUS,
            detail=message,
        )

    structured = dict(getattr(result, "structured_data", {}) or {})

    sources = [
        {
            "id": citation.citation_id,
            "label": citation.source_ref or citation.citation_id,
            "kind": (
                "web_search"
                if citation.source_type.value == "web_search"
                else "case_document"
            ),
            "document_id": citation.document_id,
            "page": citation.page_number,
            "excerpt": citation.passage or "",
            "url": citation.source_url,
            "retrieval_method": citation.retrieval_method,
            "linked_entities": citation.linked_entities,
            "status": citation.status.value,
            "support_status": citation.support_status.value,
            "reason": citation.reason,
        }
        for citation in result.citations
    ]

    sections = _structs_get(structured, "sections", {}) or {}

    return WebResearchResponse(
        case_id=case_id,
        request_id=research_request_id,
        query=payload.query,
        language=str(structured.get("language") or payload.language),
        status=result.status.value,
        outcome=str(structured.get("outcome") or "answered"),
        answer=result.answer,
        short_answer=sections.get("short_answer"),
        legal_principles=sections.get("legal_principles"),
        supporting_sources=sections.get("supporting_sources"),
        conflicts_and_gaps=sections.get("conflicts_and_gaps"),
        limitations=sections.get("limitations"),
        sources=sources,
        evidence_count=len(result.evidence),
        retrieval=_structs_get(structured, "retrieval", {}) or {},
        events=result.events or [],
        warnings=list(result.warnings),
    )


__all__ = ["router"]
