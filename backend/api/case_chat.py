"""API for the orchestrated case analysis.

The endpoint runs the multi-agent workflow over the documents of an
authorized case. A run is stored, so the page can be opened again later
and see the result of the run that is already finished.

Nothing in the report is presented as established unless a piece of
supplied evidence supports it. What could not be verified is reported
rather than hidden.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agents.context import AgentContext
from backend.agents.orchestrator import CaseAnalysisOrchestrator
from backend.agents.schemas import AgentInput
from backend.api.precedents import get_precedent_service
from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import Analysis, Document, User
from backend.database.session import SessionLocal, get_db
from backend.ml.precedents.src.schemas import PrecedentRequest
from backend.schemas.case_analysis import (
    CaseAnalysisReportResponse,
    CaseAnalysisRequest,
)
from backend.services.case_analysis_service import (
    build_failed_report,
    build_pending_report,
    build_report,
    build_similar_cases,
)
from backend.services.legal_research_factory import (
    get_legal_research_service,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cases",
    tags=["Case Analysis"],
)

ANALYSIS_TYPE = "case_analysis"
SIMILAR_CASES_TOP_K = 5
STATUS_PENDING = "PENDING"
STATUS_READY = "READY"
STATUS_FAILED = "FAILED"

_STATUS_TO_REPORT = {
    "PENDING": "pending",
    "READY": "ready",
    "FAILED": "failed",
}


def _get_llm() -> Any:
    """Return the configured language model (Gemini primary with failover)."""
    from backend.rag.llm.llm_factory import LLMFactory

    return LLMFactory.create()


async def _close_llm(llm: Any) -> None:
    """Close provider resources when the LLM implementation exposes a closer."""
    if llm is None:
        return

    close_method = getattr(llm, "close", None) or getattr(
        getattr(llm, "client", None), "close", None
    )
    if callable(close_method):
        try:
            result = close_method()
            if inspect.isawaitable(result):
                await result
        except Exception as exc:  # noqa: BLE001 - cleanup must not mask results
            logger.debug("LLM client close note (%s).", type(exc).__name__)


def _document_status(document: Any) -> Optional[str]:
    """Read document processing status across canonical and legacy column aliases."""
    return getattr(
        document,
        "processing_status",
        getattr(document, "status", None),
    )


def _parse_uuids(values: List[str]) -> List[UUID]:
    """Convert valid UUID strings to UUID instances, skipping malformed entries."""
    parsed: List[UUID] = []
    for raw in values:
        try:
            parsed.append(raw if isinstance(raw, UUID) else UUID(str(raw)))
        except (ValueError, TypeError):
            logger.warning("Skipping invalid document UUID in case analysis.")
    return parsed


def _init_multi_source_services() -> dict[str, Any]:
    """Lazily initialize eCourts, Indian Kanoon, and Knowledge Graph services without failing the run."""
    services: dict[str, Any] = {
        "ecourts_service": None,
        "indian_kanoon_service": None,
        "graph_retriever": None,
    }

    try:
        from backend.services.ecourts_factory import get_ecourts_client

        services["ecourts_service"] = get_ecourts_client()
    except Exception as exc:
        logger.debug("eCourts client unavailable: %s", exc)

    try:
        from backend.web_research.bootstrap import build_registry

        registry = build_registry()
        services["indian_kanoon_service"] = registry.get("indian_kanoon")
    except Exception as exc:
        logger.debug("Indian Kanoon connector unavailable: %s", exc)

    try:
        from backend.knowledge_graph.global_corpus_graph import (
            get_global_legal_corpus_graph,
        )

        services["graph_retriever"] = get_global_legal_corpus_graph()
    except Exception as exc:
        logger.debug("Global Knowledge Graph unavailable: %s", exc)

    return services


async def _run_analysis(
    *,
    analysis_id: UUID,
    case_id: str,
    user_id: str,
    document_ids: List[str],
    filenames: Dict[str, str],
    case_context: Dict[str, Any],
    query: Optional[str],
    language: str,
    top_k: int,
    llm: Any,
    research_service: Any,
    precedent_service: Any = None,
    similar_cases_query: Optional[str] = None,
) -> None:
    """Run the multi-agent workflow and store the report on the analysis row."""

    async with SessionLocal() as session:
        multi_services = _init_multi_source_services()
        active_llm: Any = None
        status_value = STATUS_FAILED
        payload = build_failed_report(
            case_id,
            "The analysis could not be completed.",
        )

        from backend.agents.events import event_bus

        try:
            active_llm = llm or _get_llm()
            case_uuid = UUID(str(case_id))
            await event_bus.publish(case_id, {"type": "analysis_started", "case_id": case_id, "language": language})

            context = AgentContext(
                user_id=user_id,
                case_id=case_id,
                authorized_document_ids=frozenset(filenames),
                db=session,
                llm=active_llm,
                legal_research_service=research_service,
                ecourts_service=multi_services["ecourts_service"],
                indian_kanoon_service=multi_services["indian_kanoon_service"],
                graph_retriever=multi_services["graph_retriever"],
                options={
                    "top_k": top_k,
                    "include_graph": True,
                    "sources": [
                        "ecourts",
                        "knowledge_graph",
                        "open_indian_law",
                        "indian_kanoon",
                    ],
                },
            )

            authorized_doc_ids = [
                doc_id
                for doc_id in document_ids
                if context.is_document_authorized(doc_id)
            ]

            agent_input = AgentInput(
                request_id=str(analysis_id),
                workflow_id=str(analysis_id),
                case_id=case_id,
                document_ids=authorized_doc_ids,
                query=query,
                language=language,
                authorized_context={
                    **case_context,
                    "user_id": user_id,
                    "sources": [
                        "ecourts",
                        "knowledge_graph",
                        "open_indian_law",
                        "indian_kanoon",
                    ],
                },
            )

            await event_bus.publish(case_id, {"type": "analysis_orchestrating", "case_id": case_id, "language": language})
            result = await CaseAnalysisOrchestrator().run(agent_input, context)

            if result.status.value == "failed":
                logger.warning(
                    "Case analysis run reported failure: %s",
                    result.errors,
                )
                payload = build_failed_report(
                    case_id,
                    "The analysis did not complete.",
                    result.warnings,
                )
                status_value = STATUS_FAILED
            else:
                try:
                    from backend.services.case_analyzer import LLMCaseAnalyzer

                    docs_text: Dict[str, str] = {}
                    doc_uuids = _parse_uuids(authorized_doc_ids)
                    if doc_uuids:
                        doc_rows = (
                            await session.scalars(
                                select(Document).where(
                                    Document.id.in_(doc_uuids),
                                    Document.case_id == case_uuid,
                                )
                            )
                        ).all()
                        for dr in doc_rows:
                            if not context.is_document_authorized(str(dr.id)):
                                continue
                            docs_text[str(dr.id)] = (
                                dr.normalized_text or dr.raw_text or ""
                            )

                    await event_bus.publish(case_id, {"type": "analysis_llm_extracting", "case_id": case_id, "language": language})
                    llm_analyzer = LLMCaseAnalyzer(llm=active_llm)
                    llm_analysis = await llm_analyzer.analyze(
                        case_title=case_context.get("case_title") or "Legal Matter",
                        court=case_context.get("court"),
                        case_number=case_context.get("case_number"),
                        documents_text=docs_text,
                        query=query,
                        language=language,
                    )
                    if not isinstance(result.structured_data, dict):
                        result.structured_data = {}
                    result.structured_data["llm_analysis"] = llm_analysis
                except Exception as llm_err:
                    logger.warning(
                        "LLM structured case analysis integration note: %s",
                        llm_err,
                    )

                payload = build_report(
                    case_id=case_id,
                    result=result,
                    filenames=filenames,
                )
                status_value = STATUS_READY

            if status_value == STATUS_READY:
                payload["language"] = language
                payload = await _attach_similar_cases(
                    payload,
                    precedent_service=precedent_service,
                    query=similar_cases_query,
                    language=language,
                    user_id=user_id,
                    llm=active_llm,
                )

        except Exception:  # noqa: BLE001 - stored as a failure
            logger.exception("The case analysis run failed.")
            await session.rollback()

            payload = build_failed_report(
                case_id,
                "The analysis could not be completed.",
            )
            status_value = STATUS_FAILED
        finally:
            await _close_llm(active_llm)

        try:
            row = await session.scalar(
                select(Analysis).where(Analysis.id == analysis_id)
            )

            if row is not None:
                row.status = status_value
                row.result = payload
                await session.commit()
            await event_bus.publish(
                case_id,
                {"type": "analysis_complete" if status_value == STATUS_READY else "analysis_failed", "case_id": case_id, "language": language, "status": status_value},
            )
        except Exception:
            logger.exception(
                "Failed to update analysis status for %s", analysis_id
            )
            await session.rollback()


async def _attach_similar_cases(
    payload: Dict[str, Any],
    *,
    precedent_service: Any,
    query: Optional[str],
    language: str,
    user_id: str,
    llm: Any = None,
) -> Dict[str, Any]:
    """Add retrieved similar cases to a finished report."""

    if precedent_service is None or not query:
        return payload

    payload["similar_cases"] = []

    try:
        request = PrecedentRequest(
            query=query,
            language=language,
            top_k=SIMILAR_CASES_TOP_K,
        )

        response = await asyncio.to_thread(
            precedent_service.retrieve,
            request,
        )

    except Exception:  # noqa: BLE001 - reported as a limitation
        logger.warning("The similar cases could not be retrieved.")

        limitations = list(payload.get("limitations") or [])
        limitations.append(
            "Similar cases could not be retrieved for this analysis."
        )
        payload["limitations"] = limitations

        return payload

    payload["similar_cases"] = build_similar_cases(response.results)
    if payload["similar_cases"]:
        from backend.agents.registry import get_agent

        owned_llm: Any = None
        try:
            comparison_llm = llm
            if comparison_llm is None:
                owned_llm = _get_llm()
                comparison_llm = owned_llm

            context = AgentContext(
                user_id=user_id,
                case_id=payload.get("case_id"),
                llm=comparison_llm,
            )
            for item in payload["similar_cases"][:3]:
                if not item.get("excerpt"):
                    continue
                agent_input = AgentInput(
                    request_id=uuid.uuid4().hex,
                    workflow_id="similar_case_comparison",
                    case_id=payload.get("case_id"),
                    query=query,
                    language=language,
                    authorized_context={
                        "target": query,
                        "candidates": [
                            {
                                "case_id": item["id"],
                                "title": item["title"],
                                "excerpt": item.get("excerpt"),
                                "citation": item.get("citation"),
                                "score": item.get("relevance"),
                                "method": "precedent_retrieval",
                            }
                        ],
                    },
                )
                comparison = await get_agent("similar_case").execute(
                    agent_input, agent_input.request_id, context
                )
                if comparison.status.value == "success":
                    item["comparison"] = comparison.structured_data
        except Exception as exc:  # retrieval results remain useful without comparison
            logger.warning(
                "Similar-case comparison unavailable (%s).", type(exc).__name__
            )
        finally:
            await _close_llm(owned_llm)

    return payload


def _similar_cases_query(
    *,
    case: Any,
    documents: List[Any],
    focus: Optional[str],
) -> Optional[str]:
    """Build the query used to retrieve similar cases."""

    if isinstance(focus, str) and focus.strip():
        return focus.strip()[:10_000]

    parts: List[str] = []

    for value in (
        getattr(case, "title", None),
        getattr(case, "case_number", None),
        getattr(case, "court_name", None),
        getattr(case, "case_type", None),
    ):
        if isinstance(value, str) and value.strip():
            parts.append(value.strip())

    query = " ".join(parts).strip()

    return query[:10_000] or None


def _report_from_row(row: Analysis) -> Dict[str, Any]:
    """Return the report payload stored on an analysis row."""

    result = row.result if isinstance(row.result, dict) else {}
    status_value = _STATUS_TO_REPORT.get(str(row.status).upper(), "pending")

    payload = build_pending_report(str(row.case_id))

    payload["status"] = status_value

    if status_value in {"ready", "failed"}:
        payload.update(
            {
                key: value
                for key, value in result.items()
                if key in payload and value is not None
            }
        )

    payload["case_id"] = str(row.case_id)

    return payload


@router.get(
    "/{case_id}/analysis",
    response_model=CaseAnalysisReportResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("30/minute")
async def get_case_analysis(
    request: Request,
    case_id: UUID,
    language: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseAnalysisReportResponse:
    """Return the most recent analysis of an authorized case."""

    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    rows = (
        await db.scalars(
            select(Analysis)
            .where(
                Analysis.case_id == case_id,
                Analysis.analysis_type == ANALYSIS_TYPE,
            )
            .order_by(Analysis.created_at.desc())
            .limit(10)
        )
    ).all()
    row = None
    if rows:
        if language:
            row = next(
                (r for r in rows if isinstance(r.result, dict) and r.result.get("language") == language),
                None,
            )
        if row is None:
            row = rows[0]

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No analysis has been generated for this case.",
        )

    try:
        return CaseAnalysisReportResponse.model_validate(_report_from_row(row))
    except Exception as exc:
        logger.warning("Stored analysis payload failed validation: %s", exc)
        return CaseAnalysisReportResponse.model_validate(
            build_failed_report(
                str(case_id), "Analysis data could not be parsed."
            )
        )


@router.post(
    "/{case_id}/analysis",
    response_model=CaseAnalysisReportResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("5/minute")
async def start_case_analysis(
    request: Request,
    background_tasks: BackgroundTasks,
    case_id: UUID,
    payload: CaseAnalysisRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseAnalysisReportResponse:
    """Start an analysis run for an authorized case."""

    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"EDITOR"},
    )

    # Concurrency guard: return active pending analysis if one was started recently
    pending = await db.scalar(
        select(Analysis)
        .where(
            Analysis.case_id == case_id,
            Analysis.analysis_type == ANALYSIS_TYPE,
            Analysis.status == STATUS_PENDING,
            Analysis.created_at >= datetime.now(timezone.utc) - timedelta(minutes=15),
        )
        .order_by(Analysis.created_at.desc())
        .limit(1)
    )
    if pending is not None and (not isinstance(pending.result, dict) or pending.result.get("language", "en") == payload.language):
        return CaseAnalysisReportResponse.model_validate(
            _report_from_row(pending)
        )

    document_result = await db.scalars(
        select(Document).where(Document.case_id == case_id)
    )

    documents = [
        document
        for document in document_result.all()
        if _document_status(document) in {"PROCESSED", "REVIEW_REQUIRED"}
        and isinstance(document.normalized_text, str)
        and document.normalized_text.strip()
    ]

    if not documents:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "No processed documents with extracted text are available "
                "in this case. Process a document before running an analysis."
            ),
        )

    selected = documents

    if payload.document_ids:
        requested_ids = set(payload.document_ids)
        valid_ids = {doc.id for doc in documents}
        invalid_ids = requested_ids - valid_ids
        if invalid_ids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"One or more requested documents do not exist in this case "
                    f"or have not been processed: {[str(i) for i in invalid_ids]}"
                ),
            )
        selected = [doc for doc in documents if doc.id in requested_ids]

    filenames = {str(document.id): document.filename for document in selected}

    try:
        llm = _get_llm()
    except Exception as exc:  # noqa: BLE001 - reported to the caller
        logger.warning("The language model is not configured.")

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI provider is not configured.",
        ) from exc

    try:
        research_service = await get_legal_research_service(request)
    except HTTPException:
        await _close_llm(llm)
        raise
    except Exception as exc:  # noqa: BLE001 - reported to the caller
        await _close_llm(llm)
        logger.exception("The legal research service could not be created.")

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Legal document retrieval is currently unavailable.",
        ) from exc

    try:
        precedent_service = get_precedent_service()
    except Exception:  # noqa: BLE001 - the analysis still runs
        logger.warning("The legal source service is not available.")
        precedent_service = None

    similar_cases_query = _similar_cases_query(
        case=case,
        documents=selected,
        focus=payload.query,
    )

    row = Analysis(
        case_id=case_id,
        user_id=user.id,
        analysis_type=ANALYSIS_TYPE,
        status=STATUS_PENDING,
        result={"language": payload.language},
    )

    try:
        db.add(row)
        await db.commit()
        await db.refresh(row)
    except SQLAlchemyError as exc:
        await db.rollback()
        await _close_llm(llm)
        logger.exception("Failed to persist pending analysis row.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not initiate case analysis.",
        ) from exc

    background_tasks.add_task(
        _run_analysis,
        analysis_id=row.id,
        case_id=str(case_id),
        user_id=str(user.id),
        document_ids=[str(document.id) for document in selected],
        filenames=filenames,
        case_context={
            "case_title": getattr(case, "title", None),
            "case_number": getattr(case, "case_number", None),
            "court": getattr(case, "court_name", None),
        },
        query=payload.query,
        language=payload.language,
        top_k=payload.top_k,
        llm=llm,
        research_service=research_service,
        precedent_service=precedent_service,
        similar_cases_query=similar_cases_query,
    )

    return CaseAnalysisReportResponse.model_validate(_report_from_row(row))


@router.get(
    "/{case_id}/agent-events",
    status_code=status.HTTP_200_OK,
)
@limiter.limit("20/minute")
async def stream_case_agent_events(
    request: Request,
    case_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream real-time agent activity events for an authorized case via SSE."""
    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    async def event_generator():
        from backend.agents.events import event_bus

        try:
            async for evt in event_bus.subscribe(str(case_id)):
                if await request.is_disconnected():
                    break
                if evt.get("type") == "ping":
                    yield ": keep-alive\n\n"
                else:
                    payload = json.dumps(evt, ensure_ascii=False)
                    yield f"event: agent_activity\ndata: {payload}\n\n"
        except asyncio.CancelledError:
            pass

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


__all__ = ["router"]