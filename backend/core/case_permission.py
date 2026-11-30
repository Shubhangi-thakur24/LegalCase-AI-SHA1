
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.cache import get_cached_case_access, set_cached_case_access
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

    if (getattr(case, "security_level", "PRIVATE") or "PRIVATE") == "PRIVATE":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    # Fast-path check via Redis authorization cache
    cached_role = await get_cached_case_access(case_id, user.id)
    if cached_role is not None:
        if allowed_roles is not None:
            normalized_allowed = {role.strip().upper() for role in allowed_roles}
            if cached_role not in normalized_allowed:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Insufficient case permissions",
                )
        return case

    access = await db.scalar(
        select(CaseAccess).where(
            CaseAccess.case_id == case_id,
            CaseAccess.user_id == user.id,
            CaseAccess.revoked_at.is_(None),
        )
    )

    if access is None:
        if getattr(case, "security_level", "PRIVATE") == "PUBLIC" and (
            allowed_roles is None or "VIEWER" in {role.strip().upper() for role in allowed_roles}
        ):
            return case
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    user_case_role = (access.access_role or "").strip().upper()
    await set_cached_case_access(case_id, user.id, user_case_role)

    if allowed_roles is not None:
        normalized_allowed = {role.strip().upper() for role in allowed_roles}
        if user_case_role not in normalized_allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient case permissions",
            )

    return case
