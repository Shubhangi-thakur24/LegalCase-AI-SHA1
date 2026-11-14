
from fastapi import APIRouter, HTTPException

from backend.knowledge_graph.connection import (
    verify_neo4j_connection,
)

router = APIRouter(
    prefix="/api/v1/knowledge-graph",
    tags=["Knowledge Graph"],
)


@router.get("/health")
async def knowledge_graph_health():
    try:
        result = await verify_neo4j_connection()
        return {
            "status": "connected",
            **result,
        }
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Knowledge graph database is unavailable.",
        )
