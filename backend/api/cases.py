
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import Case, CaseAccess, User
from backend.database.session import get_db
from backend.schemas.case import CaseCreate, CaseResponse, CaseUpdate

from backend.schemas.ai_case import (
    AICaseDraftRequest,
    AICaseDraftResponse,
)
from backend.services.ai_case_draft import (
    AICaseDraftError,
    generate_case_draft,
)

router = APIRouter(prefix="/api/v1/cases", tags=["Cases"])


def normalize_optional_text(value: str | None) -> str | None:
    """Trim optional text fields and convert blank strings to None."""
    if value is None:
        return None

    normalized = value.strip()
    return normalized or None


@router.post(
    "",
    response_model=CaseResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("20/minute")
async def create_case(
    request: Request,
    payload: CaseCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseResponse:
    title = payload.title.strip()

    if not title:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Case title cannot be empty",
        )

    case = Case(
        owner_id=user.id,
        title=title,
        description=normalize_optional_text(payload.description),
        case_type=normalize_optional_text(payload.case_type),
        court_name=normalize_optional_text(payload.court_name),
        case_number=normalize_optional_text(payload.case_number),
        parties=normalize_optional_text(payload.parties),
        facts=normalize_optional_text(payload.facts),
        legal_issues=normalize_optional_text(payload.legal_issues),
        filing_date=payload.filing_date,
        incident_date=payload.incident_date,
    )

    try:
        db.add(case)
        await db.commit()
        await db.refresh(case)
    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create the case. Please try again.",
        )

    return CaseResponse.model_validate(case)

@router.post(
    "/ai-draft",
    response_model=AICaseDraftResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("5/minute")
async def create_case_ai_draft(
    request: Request,
    payload: AICaseDraftRequest,
    user: User = Depends(get_current_user),
) -> AICaseDraftResponse:
    """Generate an editable case draft without saving it."""

    try:
        return await generate_case_draft(payload)

    except AICaseDraftError as exc:
        # Log a safe error code in production; never log source text
        # or credentials.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

@router.get("", response_model=list[CaseResponse])
@limiter.limit("30/minute")
async def list_cases(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[CaseResponse]:
    shared_case_ids = select(CaseAccess.case_id).where(
        CaseAccess.user_id == user.id,
        CaseAccess.revoked_at.is_(None),
    )

    result = await db.scalars(
        select(Case)
        .where(
            or_(
                Case.owner_id == user.id,
                Case.id.in_(shared_case_ids),
            )
        )
        .order_by(Case.updated_at.desc())
    )

    return [CaseResponse.model_validate(case) for case in result]


@router.get("/{case_id}", response_model=CaseResponse)
@limiter.limit("30/minute")
async def get_case(
    request: Request,
    case_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseResponse:
    # The permission helper checks existence and access.
    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    return CaseResponse.model_validate(case)


@router.patch("/{case_id}", response_model=CaseResponse)
@limiter.limit("20/minute")
async def update_case(
    request: Request,
    case_id: UUID,
    payload: CaseUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseResponse:
    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"EDITOR"},
    )

    changes = payload.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update",
        )

    if "title" in changes:
        title = changes["title"]

        if title is None or not title.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Case title cannot be empty",
            )

        changes["title"] = title.strip()

    optional_text_fields = {
        "description",
        "case_type",
        "court_name",
        "case_number",
        "parties",
        "facts",
        "legal_issues",
    }

    for field in optional_text_fields.intersection(changes):
        changes[field] = normalize_optional_text(changes[field])

    try:
        for field, value in changes.items():
            setattr(case, field, value)

        await db.commit()
        await db.refresh(case)
    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update the case. Please try again.",
        )

    return CaseResponse.model_validate(case)


@router.delete(
    "/{case_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("10/minute")
async def delete_case(
    request: Request,
    case_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    case = await db.scalar(
        select(Case).where(
            Case.id == case_id,
            Case.owner_id == user.id,
        )
    )

    if case is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    try:
        await db.delete(case)
        await db.commit()
    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete the case. Please try again.",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)
