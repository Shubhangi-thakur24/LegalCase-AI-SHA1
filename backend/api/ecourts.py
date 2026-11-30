"""Authenticated API for live court records.

The endpoints expose the court register agent. They do not read or write
any case document: the only thing a request can do is look up a court
record and return what the register reported.

A request that names a case is checked against the case access rules
before the lookup happens, so a user cannot use this endpoint to look up
a case they are not allowed to see.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agents.case_retrieval.agent import MilaanAgent
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.registry import get_agent
from backend.agents.schemas import AgentInput
from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import User
from backend.database.session import get_db
from backend.ecourts.config import VERIFIED_ENDPOINTS
from backend.schemas.ecourts import (
    ECourtsCaseResponse,
    ECourtsEvidenceResponse,
    ECourtsSearchRequest,
    ECourtsSearchResponse,
    ECourtsStatusResponse,
)
from backend.services.ecourts_factory import get_ecourts_client

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/ecourts",
    tags=["Court Records"],
)

STATUS_BY_ERROR_KIND: Dict[str, int] = {
    "provider_disabled": status.HTTP_503_SERVICE_UNAVAILABLE,
    "provider_not_configured": status.HTTP_503_SERVICE_UNAVAILABLE,
    "service_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
    "provider_authentication_failed": status.HTTP_502_BAD_GATEWAY,
    "provider_rate_limited": status.HTTP_429_TOO_MANY_REQUESTS,
    "provider_unavailable": status.HTTP_502_BAD_GATEWAY,
    "provider_timeout": status.HTTP_504_GATEWAY_TIMEOUT,
    "provider_request_rejected": status.HTTP_502_BAD_GATEWAY,
    "provider_invalid_response": status.HTTP_502_BAD_GATEWAY,
    "provider_error": status.HTTP_502_BAD_GATEWAY,
    "invalid_request": status.HTTP_422_UNPROCESSABLE_CONTENT,
}

DEFAULT_ERROR_STATUS = status.HTTP_502_BAD_GATEWAY

DETAIL_BY_ERROR_KIND: Dict[str, str] = {
    "provider_disabled": (
        "Live court records are switched off in the current configuration."
    ),
    "provider_not_configured": (
        "Live court records are not configured on this server."
    ),
    "service_unavailable": (
        "Live court records are currently unavailable."
    ),
    "provider_authentication_failed": (
        "The court register rejected the credentials of this server."
    ),
    "provider_rate_limited": (
        "The court register is rate limiting requests. Please try again."
    ),
    "provider_unavailable": (
        "The court register could not be reached. Please try again."
    ),
    "provider_timeout": (
        "The court register did not answer in time. Please try again."
    ),
    "provider_request_rejected": (
        "The court register rejected the request."
    ),
    "provider_invalid_response": (
        "The court register returned a response that could not be read."
    ),
    "provider_error": "The court register could not be read.",
    "invalid_request": "The request could not be accepted.",
}


def _resolve_case_retrieval_agent() -> Any:
    """Resolve MilaanAgent through AgentRegistry with a safe fallback."""
    for registry_key in ("case_retrieval", "milaan"):
        try:
            return get_agent(registry_key)
        except Exception:
            continue
    return MilaanAgent()


@router.post(
    "/cases/search",
    response_model=ECourtsSearchResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def search_court_records(
    request: Request,
    payload: ECourtsSearchRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ECourtsSearchResponse:
    """Return live court records that match the request."""

    case_id: str | None = None

    if payload.case_id is not None:
        await get_authorized_case(
            case_id=payload.case_id,
            user=user,
            db=db,
            allowed_roles={"VIEWER", "EDITOR"},
        )

        case_id = str(payload.case_id)

    retrieval_agent = _resolve_case_retrieval_agent()

    context = AgentContext(
        user_id=str(user.id),
        case_id=case_id,
        db=db,
        ecourts_service=get_ecourts_client(request),
        case_retrieval_agent=retrieval_agent,
    )

    agent_input = AgentInput(
        request_id=uuid.uuid4().hex,
        workflow_id=uuid.uuid4().hex,
        case_id=case_id,
        query=payload.query,
        authorized_context={
            "page_size": payload.page_size,
            "page_number": payload.page_number,
            "filters": {
                key: value
                for key, value in (
                    ("court", payload.court),
                    ("document_type", payload.document_type),
                    ("jurisdiction", payload.jurisdiction),
                    ("date_from", payload.date_from),
                    ("date_to", payload.date_to),
                )
                if value is not None
            },
        },
    )

    result = await retrieval_agent.execute(
        agent_input,
        trace_id=agent_input.request_id,
        context=context,
    )

    if result.status == AgentStatus.FAILED:
        _raise_for_failure(result)

    structured: Dict[str, Any] = dict(result.structured_data or {})

    return ECourtsSearchResponse(
        query=str(structured.get("query") or payload.query or ""),
        provider=str(structured.get("provider") or "ecourtsindia"),
        page_size=int(structured.get("page_size") or payload.page_size),
        page_number=int(structured.get("page_number") or payload.page_number),
        total_results=structured.get("total_results"),
        total_pages=structured.get("total_pages"),
        has_more=bool(structured.get("has_more")),
        case_count=int(structured.get("case_count") or 0),
        records_returned_by_register=int(
            structured.get("records_returned_by_register") or 0
        ),
        applied_filters=list(structured.get("applied_filters") or []),
        supported_filters=list(structured.get("supported_filters") or []),
        ranking=str(structured.get("ranking") or ""),
        metadata_only_count=int(structured.get("metadata_only_count") or 0),
        text_available_count=int(structured.get("text_available_count") or 0),
        full_text_retrieved=bool(structured.get("full_text_retrieved")),
        text_availability_note=str(structured.get("text_availability_note") or ""),
        retrieval_timestamp=structured.get("retrieval_timestamp"),
        cases=[
            ECourtsCaseResponse.model_validate(case)
            for case in structured.get("cases") or []
        ],
        evidence=[
            ECourtsEvidenceResponse(
                evidence_id=item.evidence_id,
                source_ref=item.source_id,
                passage_text=item.passage_text,
                retrieval_method=item.retrieval_method,
                retrieval_rank=item.retrieval_rank,
                verification_status=item.verification_status.value,
                case_id=item.case_id,
                provenance=dict(item.provenance or {}),
            )
            for item in result.evidence
        ],
        warnings=list(result.warnings),
    )


@router.get(
    "/status",
    response_model=ECourtsStatusResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("30/minute")
async def court_register_status(
    request: Request,
    user: User = Depends(get_current_user),
) -> ECourtsStatusResponse:
    """Report whether live court records can be used on this server."""

    client = get_ecourts_client(request)
    config = client.config

    return ECourtsStatusResponse(
        provider="ecourtsindia",
        enabled=config.enabled,
        configured=config.is_configured,
        available=config.is_available,
        host=config.host,
        max_page_size=config.max_page_size,
        verified_endpoints=list(VERIFIED_ENDPOINTS),
        note=(
            "The provider is switched off until ECOURTSINDIA_ENABLED is "
            "set to true. Court records are retrieved live and are never "
            "stored."
        ),
    )


def _raise_for_failure(result: Any) -> None:
    """Turn a failed agent result into the matching HTTP error."""

    structured = dict(getattr(result, "structured_data", {}) or {})

    error_kind = str(structured.get("error_kind") or "provider_error")

    status_code = STATUS_BY_ERROR_KIND.get(error_kind, DEFAULT_ERROR_STATUS)
    detail = DETAIL_BY_ERROR_KIND.get(error_kind, "The court register lookup failed.")

    logger.warning("Court register lookup failed: %s", error_kind)

    raise HTTPException(status_code=status_code, detail=detail)


__all__ = ["router"]