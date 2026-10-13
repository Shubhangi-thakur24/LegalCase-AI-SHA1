
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import Case, CaseAccess, User


async def get_authorized_case(
    case_id: UUID,
    user: User,
    db: AsyncSession,
    allowed_roles: set[str] | None = None,
) -> Case:
    case = await db.scalar(
        select(Case).where(Case.id == case_id)
    )

    if case is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    if case.owner_id == user.id:
        return case

    access = await db.scalar(
        select(CaseAccess).where(
            CaseAccess.case_id == case_id,
            CaseAccess.user_id == user.id,
            CaseAccess.revoked_at.is_(None),
        )
    )

    if access is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    if allowed_roles is not None and access.access_role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient case permissions",
        )

    return case
