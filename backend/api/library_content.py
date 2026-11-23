"""API endpoints for authentic Indian legal repository content exploration."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.core.dependencies import get_current_user
from backend.database.models import User
from backend.legal_research.ingestion_service import content_ingestion_pipeline
from backend.legal_research.open_law_service import search_open_law_catalog
from backend.legal_research.repository_service import LegalRepositoryService

router = APIRouter(
    prefix="/api/v1/library/content",
    tags=["Legal Repository Content"],
)

_service = LegalRepositoryService()


@router.get("/search")
async def search_legal_materials(
    query: Optional[str] = Query(None, description="Search term, citation, or legal keywords"),
    category: Optional[str] = Query(None, description="Filter: supreme_court, high_court, bare_acts, law_books, scholarly, commentaries, or all"),
    court: Optional[str] = Query(None, description="Filter by court name"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (e.g. UPHELD, OVERRULED, CURRENT)"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Search authentic legal repository across all document categories."""
    return _service.search_materials(
        query=query,
        category=category,
        court=court,
        status=status_filter,
        limit=limit,
        offset=offset,
    )


@router.get("/acts")
async def list_bare_acts(
    category: Optional[str] = Query(None, description="Category filter (e.g. Criminal, Civil, Corporate)"),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """List 28+ authentic Central and State Bare Acts."""
    return _service.list_bare_acts(category=category)


@router.get("/acts/{act_id}")
async def get_bare_act_detail(
    act_id: str,
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get full bare act with all chapters and authentic sections."""
    act = _service.get_bare_act_by_id(act_id)
    if not act:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bare Act with ID '{act_id}' not found.",
        )
    return act


@router.get("/books")
async def list_law_books(
    subject: Optional[str] = Query(None, description="Subject filter (e.g. Constitutional, Jurisprudence, Evidence)"),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """List open-access law books and treatises with authorized repository links."""
    return _service.list_law_books(subject=subject)


@router.get("/papers")
async def list_scholarly_papers(
    query: Optional[str] = Query(None, description="Keywords or authors"),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """List peer-reviewed law journal publications and research papers."""
    return _service.list_scholarly_papers(query=query)


@router.get("/commentaries")
async def list_legal_commentaries(
    category: Optional[str] = Query(None, description="Category filter"),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """List substantive editorial commentaries, procedural handbooks, and legal stories."""
    return _service.list_commentaries(category=category)


@router.get("/history")
async def list_legal_history(
    category: Optional[str] = Query(None, description="Category filter"),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """List legal history, landmark case studies, and educational legal readings."""
    return _service.list_legal_history(category=category)


@router.get("/coverage")
@router.get("/admin/stats")
async def get_content_coverage_stats(
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Administrative metrics: real database and repository counts by category with 200 target tracking."""
    return _service.get_coverage_stats()


@router.post("/ingest/batch")
async def ingest_document_batch(
    payload: Dict[str, Any],
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Batch ingestion endpoint: validates, deduplicates, and classifies legal documents."""
    documents = payload.get("documents", [])
    if not isinstance(documents, list):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payload must contain a 'documents' list.",
        )
    return content_ingestion_pipeline.ingest_batch(documents)


@router.get("/open-law/search")
async def search_open_law_materials(
    query: Optional[str] = Query(None, description="Search term or citation"),
    category: Optional[str] = Query(None, description="Filter: bare_acts, supreme_court, high_courts, tribunals"),
    court: Optional[str] = Query(None, description="Filter by court/authority name"),
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """Search Open India Law catalog (CC BY 4.0) across legislation and judgments."""
    return search_open_law_catalog(query, category=category, court=court, limit=limit)
