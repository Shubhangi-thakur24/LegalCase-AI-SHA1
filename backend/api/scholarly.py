"""Scholarly legal papers and journal publications API."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.dependencies import get_current_user
from backend.database.models import User
from backend.database.session import get_db
from backend.legal_research.open_law_service import search_verified_catalog

router = APIRouter(prefix="/api/v1/scholarly", tags=["Scholarly"])


@router.get("")
@router.get("/")
async def list_scholarly_papers(
    query: Optional[str] = Query(None, description="Keywords or authors"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """List sourced scholarly papers from the verified catalog."""
    records, _ = await search_verified_catalog(
        db, query, categories=["scholarly", "research_papers"], limit=100
    )
    return [
        {
            "id": item.doc_id,
            "title": item.title,
            "citation": item.citation_or_number,
            "publisher": item.author_publisher,
            "date": item.publication_date,
            "source_url": item.source_url,
            "verification_status": item.verification_status,
            "completeness_status": item.completeness_status,
            "abstract": (item.full_text or "")[:1200],
        }
        for item in records
    ]
