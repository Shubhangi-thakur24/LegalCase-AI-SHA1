"""API for building the knowledge graph from eCourts case records.

Triggering this endpoint fetches live court records from the eCourtsIndia
Partner API and indexes them into Neo4j as case documents, chunks,
entities, and the relationships between them (heard_by, filed_by,
against, represented_by, governed_by, invokes, heard_at, advocates_for).

When judgment or order text is available on a case record, the builder
also indexes that full text as additional graph chunks.

The build is scoped to authorized cases when a ``case_id`` is supplied.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import User
from backend.database.session import get_db
from backend.ecourts.client import ECourtsClient
from backend.services.ecourts_factory import get_ecourts_client
from backend.web_research.ecourts_kg_builder import ECourtsKGBuilder
from backend.schemas.web_research import WebResearchRequest  # reused for query shape

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/knowledge-graph",
    tags=["Knowledge Graph Build"],
)

MAX_BUILD_CASES = 20


@router.post(
    "/build/ecourts",
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("5/minute")
async def build_kg_from_ecourts(
    request: Request,
    payload: WebResearchRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Build knowledge-graph entries from eCourts case records.

    The request body carries a search ``query``. The builder fetches
    matching live court records from eCourts and indexes them into Neo4j
    as documents, chunks, entities, and relationships. When ``case_id``
    is provided, the build is scoped to that authorized case only.
    """

    case_id: str | None = None
    if payload.case_id:
        await get_authorized_case(
            case_id=payload.case_id,
            user=user,
            db=db,
            allowed_roles={"VIEWER", "EDITOR"},
        )
        case_id = str(payload.case_id)

    try:
        ecourts_client = get_ecourts_client(request)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("The eCourts client could not be created.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Live court records are not configured on this server.",
        ) from exc

    builder = ECourtsKGBuilder(
        ecourts_client=ecourts_client,
        max_cases=min(payload.top_k, MAX_BUILD_CASES),
        index_full_text=True,
    )

    try:
        result = await builder.build_from_query(
            query=payload.query,
            case_id=case_id,
            page_size=min(payload.top_k, MAX_BUILD_CASES),
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Knowledge graph build from eCourts failed.")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"The knowledge graph build failed: {exc}",
        ) from exc

    if result.get("errors") and result.get("cases_indexed", 0) == 0:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "No cases could be indexed into the knowledge graph. "
                + "; ".join(result.get("errors", [])[:3])
            ),
        )

    return {
        "request_id": uuid.uuid4().hex,
        "status": result["status"],
        "query": result["query"],
        "cases_fetched": result["cases_fetched"],
        "cases_indexed": result["cases_indexed"],
        "entities_indexed": result.get("entities_indexed", 0),
        "relationships_indexed": result.get("relationships_indexed", 0),
        "full_text_chunks": result.get("full_text_chunks", 0),
        "source_provider": result["source_provider"],
        "graph_available": result["graph_available"],
        "started_at": result["started_at"],
        "finished_at": result["finished_at"],
        "warnings": result.get("warnings", []),
        "errors": result.get("errors", []),
    }


__all__ = ["router"]
