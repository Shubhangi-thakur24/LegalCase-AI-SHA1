from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Query, status, WebSocket
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.jwt_service import decode_access_token
from backend.database.models import User
from backend.database.session import get_db

# Single canonical role that carries full platform authority.
SUPER_ADMIN_ROLE = "SUPER_ADMIN"

bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = UUID(payload["sub"])
    except (jwt.InvalidTokenError, ValueError, KeyError):
        raise unauthorized from None

    try:
        user = await db.scalar(select(User).where(User.id == user_id))
    except Exception:
        # Retry once on transient database connection reset
        user = await db.scalar(select(User).where(User.id == user_id))

    if user is None or not user.is_active:
        raise unauthorized

    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "email_not_verified", "message": "Verify your email before continuing."},
        )

    return user


def require_super_admin(user: User = Depends(get_current_user)) -> User:
    """Raise 403 unless the authenticated user holds the SUPER_ADMIN role."""
    if (user.role or "").strip().upper() != SUPER_ADMIN_ROLE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super-administrator access is required for this operation.",
        )
    return user


async def get_current_user_ws(
    websocket: WebSocket,
    token: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Get current user from WebSocket connection using token query parameter."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token",
    )

    if not token:
        raise unauthorized

    try:
        payload = decode_access_token(token)
        user_id = UUID(payload["sub"])
    except (jwt.InvalidTokenError, ValueError, KeyError):
        raise unauthorized from None

    try:
        user = await db.scalar(select(User).where(User.id == user_id))
    except Exception:
        # Retry once on transient database connection reset
        user = await db.scalar(select(User).where(User.id == user_id))

    if user is None or not user.is_active:
        raise unauthorized

    if not user.is_verified:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Email verification is required.")

    return user

