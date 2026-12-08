"""Authenticated API for live web research.

Exposes the WebResearchOrchestrator. It answers a legal question using
local RAG, live web search, or both, and reports the sources and
verification status behind the answer.

The endpoint follows the same auth/permission pattern as the existing
legal research endpoint.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Any, AsyncIterator, Dict, Optional
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from fastapi.responses import StreamingResponse

from backend.agents.context import AgentContext
from backend.agents.legal_research.agent import Khoj
from backend.agents.schemas import AgentInput
from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import Document, User
from backend.database.models import AuditLog
from backend.database.session import get_db
from backend.services.legal_research_factory import get_legal_research_service
from backend.web_research.bootstrap import build_registry
from backend.web_research.connectors.registry import ConnectorRegistry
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


def _graph_retriever() -> Any:
    try:
        from backend.knowledge_graph.global_corpus_graph import get_global_legal_corpus_graph

        return get_global_legal_corpus_graph()
    except Exception:
        logger.info("Knowledge graph retrieval is unavailable for this research request.")
        return None


def get_cached_registry() -> ConnectorRegistry:
    global _CACHED_REGISTRY
    if _CACHED_REGISTRY is None:
        _CACHED_REGISTRY = build_registry()
    return _CACHED_REGISTRY


def _effective_registry(search_sources: Optional[list[str]]) -> ConnectorRegistry:
    registry = get_cached_registry()
    if search_sources == ["tavily"]:
        tavily = registry.get("tavily")
        in_cooldown = bool(tavily and hasattr(tavily, "_in_cooldown") and tavily._in_cooldown())
        has_key = bool(tavily and hasattr(tavily, "_resolve_api_key") and tavily._resolve_api_key())
        if tavily is not None and has_key and not in_cooldown:
            scoped = ConnectorRegistry()
            scoped.register(tavily)
            return scoped
    return registry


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

    case = await get_authorized_case(
        case_id=case_uuid,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    if str(getattr(case, "security_level", "") or "").upper() == "PRIVATE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="External web research is disabled for PRIVATE cases to protect client confidentiality. Use Case Research instead.",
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
        research_service = await get_legal_research_service(request)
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

    registry = _effective_registry(payload.search_sources)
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
        graph_retriever=_graph_retriever(),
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
            "doc_id": getattr(citation, "doc_id", None) or citation.document_id,
            "page": citation.page_number,
            "excerpt": (citation.passage or "")[:1200],
            "full_text": citation.passage or "",
            "url": citation.source_url,
            "retrieval_method": citation.retrieval_method,
            "linked_entities": citation.linked_entities,
            "status": citation.status.value,
            "support_status": citation.support_status.value,
            "reason": citation.reason,
            "title": citation.title,
            "court": getattr(citation, "court", None),
            "citation_ref": getattr(citation, "citation_number", None),
            "authority_class": citation.authority_class,
            "publication_date": citation.publication_date,
            "search_score": citation.search_score,
            "source_classification": getattr(citation, "source_classification", None),
            "retrieval_status": getattr(citation, "retrieval_status", None),
            "availability_message": getattr(citation, "availability_message", None),
            "page_count": getattr(citation, "page_count", None),
            "mime_type": getattr(citation, "mime_type", None),
            "resolved_document_url": getattr(citation, "resolved_document_url", None),
            "reader_url": getattr(citation, "reader_url", None),
            "file_url": getattr(citation, "file_url", None),
            "has_readable_document": getattr(citation, "retrieval_status", None) in {"VERIFIED", "PARTIALLY_EXTRACTED"},
            "has_original_file": bool(getattr(citation, "file_url", None)),
        }
        for citation in result.citations
    ]

    sections = _structs_get(structured, "sections", {}) or {}

    response = WebResearchResponse(
        case_id=case_id,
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
        retrieval=_structs_get(structured, "retrieval", {}) or {},
        events=result.events or [],
        warnings=list(result.warnings),
    )
    db.add(AuditLog(
        user_id=user.id,
        action="web_research_completed",
        resource_type="case",
        resource_id=str(case_id),
        detail={
            "request_id": research_request_id,
            "mode": structured.get("mode"),
            "evidence_count": len(result.evidence),
            "duplicates_removed": structured.get("duplicates_removed", 0),
            "sources": [
                {
                    "label": source.label,
                    "url": source.url,
                    "title": source.title,
                    "authority_class": source.authority_class,
                    "publication_date": source.publication_date,
                    "search_score": source.search_score,
                    "status": source.status,
                    "support_status": source.support_status,
                    "excerpt": source.excerpt[:1000],
                }
                for source in response.sources
            ],
        },
    ))
    await db.commit()
    return response


def _sse_event(event: str, data: Dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


def _step_message(event_name: str, data: Dict[str, Any]) -> str:
    if event_name == "tavily_search_started":
        return str(data.get("message") or f"Searching legal web sources for: {data.get('query', '')}")
    if event_name == "tavily_search_completed":
        return f"External legal search completed ({data.get('hits', 0)} results found)."
    if event_name == "local_retrieval_completed":
        return f"Retrieved {data.get('passages', 0)} passages from case records."
    if event_name == "fusion_completed":
        return f"Fused {data.get('items', 0)} unique legal authorities."
    if event_name == "synthesis_started":
        return "Synthesizing grounded legal brief..."
    return event_name.replace("_", " ").capitalize()


def _format_sources(result: Any) -> list[dict[str, Any]]:
    return [
        {
            "id": citation.citation_id,
            "label": citation.source_ref or citation.citation_id,
            "kind": (
                "web_search"
                if citation.source_type.value == "web_search"
                else "case_document"
            ),
            "document_id": citation.document_id,
            "doc_id": getattr(citation, "doc_id", None) or citation.document_id,
            "page": citation.page_number,
            "excerpt": (citation.passage or "")[:1200],
            "full_text": citation.passage or "",
            "url": citation.source_url,
            "title": citation.title or citation.source_ref or citation.citation_id,
            "court": getattr(citation, "court", None),
            "citation_ref": getattr(citation, "citation_number", None),
            "retrieval_method": citation.retrieval_method,
            "publication_date": citation.publication_date,
            "authority_class": citation.authority_class,
            "search_score": citation.search_score,
            "linked_entities": citation.linked_entities,
            "status": citation.status.value,
            "support_status": citation.support_status.value,
            "reason": citation.reason,
            "source_classification": getattr(citation, "source_classification", None),
            "retrieval_status": getattr(citation, "retrieval_status", None),
            "availability_message": getattr(citation, "availability_message", None),
            "page_count": getattr(citation, "page_count", None),
            "mime_type": getattr(citation, "mime_type", None),
            "resolved_document_url": getattr(citation, "resolved_document_url", None),
            "reader_url": getattr(citation, "reader_url", None),
            "file_url": getattr(citation, "file_url", None),
            "has_readable_document": getattr(citation, "retrieval_status", None) in {"VERIFIED", "PARTIALLY_EXTRACTED"},
            "has_original_file": bool(getattr(citation, "file_url", None)),
        }
        for citation in result.citations
    ]


def _stream_web_research(
    *,
    request: Request,
    payload: WebResearchRequest,
    user: User,
    db: Any,
    case_id: Optional[UUID] = None,
    authorized_ids: Optional[set[str]] = None,
    selected_ids: Optional[set[str]] = None,
) -> StreamingResponse:
    async def event_generator() -> AsyncIterator[str]:
        queue: asyncio.Queue[tuple[str, Dict[str, Any]] | None] = asyncio.Queue()

        def on_event(event_name: str, data: Dict[str, Any]) -> None:
            queue.put_nowait((event_name, data))

        try:
            research_service = await get_legal_research_service(request)
        except Exception:  # noqa: BLE001
            research_service = None

        try:
            from backend.rag.llm.llm_factory import LLMFactory

            llm = LLMFactory.create()
        except Exception as exc:  # noqa: BLE001
            logger.warning("The language model is not configured: %s", exc)
            llm = None

        registry = _effective_registry(payload.search_sources)
        validator = CitationValidator(registry)
        khoj = Khoj(llm=llm, research_service=research_service) if research_service else None
        orchestrator = WebResearchOrchestrator(
            connector_registry=registry,
            validator=validator,
            khoj_agent=khoj,
            llm=llm,
            on_event=on_event,
        )

        auth_set = authorized_ids or set()
        sel_set = selected_ids or set()
        context = AgentContext(
            user_id=str(user.id),
            case_id=str(case_id) if case_id else None,
            authorized_document_ids=auth_set,
            db=db,
            llm=llm,
            legal_research_service=research_service,
            web_research_service=orchestrator,
            graph_retriever=_graph_retriever(),
            options={"top_k": payload.top_k, "language": payload.language},
        )
        agent_input = AgentInput(
            request_id=uuid.uuid4().hex,
            workflow_id=uuid.uuid4().hex,
            case_id=case_id,
            document_ids=sorted(sel_set),
            query=payload.query,
            language=payload.language,
            authorized_context={"filters": payload.filters, "top_k": payload.top_k},
        )

        async def run_orchestrator():
            try:
                return await orchestrator.execute(
                    agent_input,
                    trace_id=agent_input.request_id,
                    context=context,
                )
            finally:
                queue.put_nowait(None)

        task = asyncio.create_task(run_orchestrator())
        while True:
            item = await queue.get()
            if item is None:
                break
            ev_name, ev_data = item
            yield _sse_event("step", {"step": ev_name, "message": _step_message(ev_name, ev_data)})

        try:
            result = await task
        except Exception as exc:  # noqa: BLE001
            logger.exception("Streaming web research failed.")
            yield _sse_event("error", {"message": "The web research request could not be completed."})
            return

        if result.status.value == "failed":
            structured = dict(getattr(result, "structured_data", {}) or {})
            yield _sse_event("error", {
                "message": str(structured.get("error") or "Web research request could not be completed."),
            })
            return

        structured = dict(getattr(result, "structured_data", {}) or {})
        if case_id is not None:
            db.add(AuditLog(
                user_id=user.id,
                action="web_research_completed",
                resource_type="case",
                resource_id=str(case_id),
                detail={
                    "request_id": agent_input.request_id,
                    "mode": structured.get("mode"),
                    "evidence_count": len(result.evidence),
                    "duplicates_removed": structured.get("duplicates_removed", 0),
                    "sources": [
                        {**source, "excerpt": source.get("excerpt", "")[:1000]}
                        for source in _format_sources(result)
                    ],
                },
            ))
            await db.commit()

        sources = _format_sources(result)
        yield _sse_event("sources", {
            "sources": sources,
            "recommended_articles": [],
            "suggested_queries": [],
        })

        answer = result.answer or ""
        chunk_size = 48
        for idx in range(0, len(answer), chunk_size):
            yield _sse_event("token", {"delta": answer[idx : idx + chunk_size]})
            await asyncio.sleep(0)

        yield _sse_event("done", {
            "status": result.status.value,
            "outcome": str(structured.get("outcome") or "answered"),
        })

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/{case_id}/web-research/stream")
@limiter.limit("10/minute")
async def stream_web_research_case(
    request: Request,
    case_id: UUID,
    payload: WebResearchRequest,
    user: User = Depends(get_current_user),
    db=Depends(get_db),
) -> StreamingResponse:
    """Stream case-scoped live web research (Tavily + local RAG) via SSE."""
    case_uuid = UUID(str(case_id)) if not isinstance(case_id, UUID) else case_id
    case = await get_authorized_case(
        case_id=case_uuid,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    if str(getattr(case, "security_level", "") or "").upper() == "PRIVATE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="External web research is disabled for PRIVATE cases to protect client confidentiality. Use Case Research instead.",
        )

    document_result = await db.scalars(
        __import__("sqlalchemy", fromlist=["select"]).select(Document).where(
            Document.case_id == case_uuid
        )
    )
    authorized_ids = {
        str(document.id)
        for document in document_result.all()
        if document.status in {"PROCESSED", "REVIEW_REQUIRED"}
        and isinstance(getattr(document, "normalized_text", None), str)
        and document.normalized_text.strip()
    }
    selected = authorized_ids
    if payload.document_ids:
        requested = set(str(d) for d in payload.document_ids)
        if requested - authorized_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="A requested document is outside the authorized scope of this case.",
            )
        selected = requested

    return _stream_web_research(
        request=request,
        payload=payload,
        user=user,
        db=db,
        case_id=case_uuid,
        authorized_ids=authorized_ids,
        selected_ids=selected,
    )


standalone_research_router = APIRouter(
    prefix="/api/v1/research/web",
    tags=["Web Research"],
)

legal_research_stream_router = APIRouter(
    prefix="/api/v1",
    tags=["Web Research"],
)


@legal_research_stream_router.post("/legal-research/stream")
@limiter.limit("10/minute")
async def stream_standalone_legal_research(
    request: Request,
    payload: WebResearchRequest,
    user: User = Depends(get_current_user),
    db=Depends(get_db),
) -> StreamingResponse:
    """Stream standalone public web research (Tavily) via SSE."""
    return _stream_web_research(
        request=request,
        payload=payload,
        user=user,
        db=db,
    )


@standalone_research_router.get("/status")
async def web_research_status() -> dict[str, str]:
    return {"status": "available", "service": "Web Research"}


__all__ = ["router", "standalone_research_router", "legal_research_stream_router"]
