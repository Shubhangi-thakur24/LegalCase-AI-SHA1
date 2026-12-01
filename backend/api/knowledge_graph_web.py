"""API for building the knowledge graph from accessible web research sources.

Endpoints:
- POST /api/v1/knowledge-graph/build/indian-kanoon — index judgments from Indian Kanoon
- POST /api/v1/knowledge-graph/build/ijfmr — index research papers from IJFMR

Each endpoint searches the accessible source, fetches results, extracts
entities and relationships, and indexes everything into Neo4j.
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
from backend.schemas.web_research import WebResearchRequest
from backend.web_research.bootstrap import build_registry
from backend.web_research.web_research_kg_builder import WebResearchKGBuilder

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/knowledge-graph",
    tags=["Knowledge Graph Build"],
)

MAX_BUILD_RESULTS = 20


def _get_connector(
    registry: Any,
    name: str,
) -> Any:
    """Return a connector from the registry, raising 503 if unavailable."""

    connector = registry.get(name)
    if connector is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Connector '{name}' is not registered.",
        )
    return connector


@router.post(
    "/build/indian-kanoon",
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("5/minute")
async def build_kg_from_indian_kanoon(
    request: Request,
    payload: WebResearchRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Build knowledge-graph entries from Indian Kanoon judgments.

    Searches Indian Kanoon for judgments matching ``query``, fetches the
    full text of each result, extracts entities (parties, judges, courts,
    acts, sections), and indexes them into Neo4j.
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

    registry = build_registry()
    connector = _get_connector(registry, "indian_kanoon")

    builder = WebResearchKGBuilder(
        connector=connector,
        max_results=min(payload.top_k, MAX_BUILD_RESULTS),
    )

    try:
        result = await builder.build_from_query(
            query=payload.query,
            top_k=min(payload.top_k, MAX_BUILD_RESULTS),
        )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("Knowledge graph build from Indian Kanoon failed.")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"The knowledge graph build failed: {exc}",
        ) from exc

    if result.get("errors") and result.get("results_indexed", 0) == 0:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "No judgments could be indexed into the knowledge graph. "
                + "; ".join(result.get("errors", [])[:3])
            ),
        )

    return {
        "request_id": uuid.uuid4().hex,
        "status": result["status"],
        "query": result["query"],
        "source": result["source"],
        "results_found": result["results_found"],
        "results_indexed": result["results_indexed"],
        "entities_indexed": result.get("entities_indexed", 0),
        "relationships_indexed": result.get("relationships_indexed", 0),
        "full_text_chunks": result.get("full_text_chunks", 0),
        "graph_available": result["graph_available"],
        "started_at": result["started_at"],
        "finished_at": result["finished_at"],
        "warnings": result.get("warnings", []),
        "errors": result.get("errors", []),
    }


@router.post(
    "/build/ijfmr",
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("5/minute")
async def build_kg_from_ijfmr(
    request: Request,
    payload: WebResearchRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Build knowledge-graph entries from IJFMR research papers.

    Searches IJFMR for papers matching ``query``, fetches the abstract
    page of each result, extracts entities (authors, institutions, laws,
    acts), and indexes them into Neo4j.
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

    registry = build_registry()
    connector = _get_connector(registry, "ijfmr")

    builder = WebResearchKGBuilder(
        connector=connector,
        max_results=min(payload.top_k, MAX_BUILD_RESULTS),
    )

    try:
        result = await builder.build_from_query(
            query=payload.query,
            top_k=min(payload.top_k, MAX_BUILD_RESULTS),
        )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("Knowledge graph build from IJFMR failed.")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"The knowledge graph build failed: {exc}",
        ) from exc

    if result.get("errors") and result.get("results_indexed", 0) == 0:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "No papers could be indexed into the knowledge graph. "
                + "; ".join(result.get("errors", [])[:3])
            ),
        )

    return {
        "request_id": uuid.uuid4().hex,
        "status": result["status"],
        "query": result["query"],
        "source": result["source"],
        "results_found": result["results_found"],
        "results_indexed": result["results_indexed"],
        "entities_indexed": result.get("entities_indexed", 0),
        "relationships_indexed": result.get("relationships_indexed", 0),
        "full_text_chunks": result.get("full_text_chunks", 0),
        "graph_available": result["graph_available"],
        "started_at": result["started_at"],
        "finished_at": result["finished_at"],
        "warnings": result.get("warnings", []),
        "errors": result.get("errors", []),
    }


__all__ = ["router"]
