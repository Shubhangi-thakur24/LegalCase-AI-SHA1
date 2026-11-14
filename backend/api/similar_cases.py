"""API for the similar cases identified for a case.

The list is the one the most recent analysis retrieved for the case. A
case that has not been analysed yet has no similar cases, because
nothing was retrieved for it.
"""

import logging
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.database.models import Analysis, User
from backend.database.session import get_db
from backend.schemas.case_analysis import SimilarCaseResponse
from backend.services.case_analysis_service import similar_cases_from_payload

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cases",
    tags=["Similar Cases"],
)


@router.get(
    "/{case_id}/similar",
    response_model=List[SimilarCaseResponse],
    status_code=status.HTTP_200_OK,
)
async def list_similar_cases(
    case_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[SimilarCaseResponse]:
    """Return the similar cases identified for an authorized case."""

    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    row = await db.scalar(
        select(Analysis)
        .where(Analysis.case_id == case_id)
        .order_by(Analysis.created_at.desc())
        .limit(1)
    )

    if row is None:
        return []

    models: List[SimilarCaseResponse] = []

    for item in similar_cases_from_payload(row.result):
        try:
            models.append(SimilarCaseResponse.model_validate(item))
        except ValidationError:
            logger.warning("A stored similar case could not be read.")
            continue

    return models
