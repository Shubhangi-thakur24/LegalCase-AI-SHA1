"""API for source-grounded important-fact extraction and line highlighting."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import Document, User
from backend.database.session import get_db
from backend.schemas.important_facts import ImportantFactsResponse
from backend.services.important_facts import (
    ImportantFactsError,
    extract_important_facts,
)

router = APIRouter(prefix="/api/v1/cases", tags=["Important Facts"])


@router.post(
    "/{case_id}/documents/{document_id}/important-facts",
    response_model=ImportantFactsResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def analyse_important_facts(
    request: Request,
    case_id: UUID,
    document_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ImportantFactsResponse:
    """Return exact text spans for highlighting in a processed case document.

    This endpoint does not change the document or save the generated analysis.
    """
    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    document = await db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.case_id == case_id,
        )
    )
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found in this case.",
        )

    if document.status not in {"PROCESSED", "REVIEW_REQUIRED"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Process the document before extracting important facts.",
        )

    source_text = document.normalized_text or ""
    try:
        result = await extract_important_facts(
            document_id=document.id,
            text=source_text,
            language=document.language,
        )
        return result
    except ImportantFactsError as exc:
        message = str(exc)
        if message.startswith("AI configuration is missing") or "not configured" in message:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="AI extraction service is not configured or unavailable.",
            ) from exc
        if "exceeds the current analysis limit" in message:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=message,
            ) from exc
        if "has no text" in message:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=message,
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI extraction failed to analyze document text.",
        ) from exc
