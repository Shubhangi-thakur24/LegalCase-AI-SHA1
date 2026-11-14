
"""API for important facts extraction and source-text highlighting."""

from uuid import UUID
from typing import Any, cast

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.database.models import Document, User
from backend.database.session import get_db
from backend.services.important_facts import (
    ImportantFactsError,
    extract_important_facts,
)

ImportantFactsResponse = dict[str, Any]


router = APIRouter(
    prefix="/api/v1/cases",
    tags=["Important Facts"],
)


@router.post(
    "/{case_id}/documents/{document_id}/important-facts",
    response_model=ImportantFactsResponse,
    status_code=status.HTTP_200_OK,
)
async def analyse_important_facts(
    case_id: UUID,
    document_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ImportantFactsResponse:
    """Analyse a processed document without modifying its contents."""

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
        return cast(
            ImportantFactsResponse,
            await extract_important_facts(
                document_id=document.id,
                text=source_text,
                language=document.language,
            ),
        )

    except ImportantFactsError as exc:
        message = str(exc)

        if message.startswith("AI configuration is missing"):
            error_status = status.HTTP_503_SERVICE_UNAVAILABLE
        elif "analysis limit" in message:
            error_status = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
        elif "has no text" in message:
            error_status = status.HTTP_422_UNPROCESSABLE_ENTITY
        else:
            error_status = status.HTTP_502_BAD_GATEWAY

        raise HTTPException(
            status_code=error_status,
            detail=message,
        ) from exc
