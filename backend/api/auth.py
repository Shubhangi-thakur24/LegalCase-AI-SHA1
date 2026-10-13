
from datetime import datetime, timezone
from typing import Literal, cast
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.dependencies import bearer, get_current_user
from backend.core.jwt_service import create_access_token
from backend.core.rate_limit import limiter
from backend.core.refresh_tokens import (
    generate_refresh_token,
    hash_refresh_token,
    refresh_expiry,
)
from backend.core.security import hash_password, verify_password
from backend.database.models import RefreshSession, User
from backend.database.session import get_db
from backend.schemas.auth import (
    LoginRequest,
    RefreshResponse,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

from backend.core.csrf import (
    clear_csrf_cookie,
    generate_csrf_token,
    set_csrf_cookie,
    validate_csrf,
)


router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def set_refresh_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key="refresh_token",
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=cast(
            Literal["lax", "strict", "none"],
            settings.cookie_samesite,
        ),
        path="/api/v1/auth",
        max_age=settings.jwt_refresh_token_expire_days * 86400,
    )


def clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key="refresh_token",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=cast(
            Literal["lax", "strict", "none"],
            settings.cookie_samesite,
        ),
        path="/api/v1/auth",
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("5/hour")
async def register(
    request: Request,
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    email = str(payload.email).lower()

    existing_user = await db.scalar(
        select(User.id).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role="USER",
    )

    db.add(user)

    try:
        await db.commit()
        await db.refresh(user)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        ) from None

    return UserResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        role=user.role,
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("5/minute")
async def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
    
):
    email = str(payload.email).lower()

    user = await db.scalar(
        select(User).where(User.email == email)
    )

    if user is None or not verify_password(
        payload.password,
        user.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )

    settings = get_settings()
    access_token = create_access_token(user.id, user.role)
    refresh_token = generate_refresh_token()

    db.add(
        RefreshSession(
            user_id=user.id,
            family_id=uuid4(),
            token_hash=hash_refresh_token(refresh_token),
            expires_at=refresh_expiry(),
        )
    )

    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    set_refresh_cookie(response, refresh_token)
    csrf_token = generate_csrf_token()
    set_csrf_cookie(response, csrf_token)

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.jwt_access_token_expire_minutes * 60,
    )


@router.post("/refresh", response_model=RefreshResponse)
@limiter.limit("10/minute")
async def refresh_access_token(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    validate_csrf(request)
    refresh_token = request.cookies.get("refresh_token")

    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token",
    )

    if not refresh_token:
        raise unauthorized

    token_hash = hash_refresh_token(refresh_token)

    session = await db.scalar(
        select(RefreshSession)
        .where(RefreshSession.token_hash == token_hash)
        .with_for_update()
    )

    if session is None:
        clear_refresh_cookie(response)
        raise unauthorized

    now = datetime.now(timezone.utc)

    if session.revoked_at is not None:
        await db.execute(
            update(RefreshSession)
            .where(RefreshSession.family_id == session.family_id)
            .where(RefreshSession.revoked_at.is_(None))
            .values(revoked_at=now)
            .execution_options(synchronize_session=False)
        )
        await db.commit()
        clear_refresh_cookie(response)
        raise unauthorized

    if session.expires_at <= now:
        session.revoked_at = now
        await db.commit()
        clear_refresh_cookie(response)
        raise unauthorized

    user = await db.scalar(
        select(User).where(User.id == session.user_id)
    )

    if user is None or not user.is_active:
        session.revoked_at = now
        await db.commit()
        clear_refresh_cookie(response)
        raise unauthorized

    session.revoked_at = now

    new_refresh_token = generate_refresh_token()

    db.add(
        RefreshSession(
            user_id=user.id,
            family_id=session.family_id,
            token_hash=hash_refresh_token(new_refresh_token),
            expires_at=refresh_expiry(),
        )
    )

    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    set_refresh_cookie(response, new_refresh_token)
    csrf_token = generate_csrf_token()
    set_csrf_cookie(response, csrf_token)

    return RefreshResponse(
        access_token=create_access_token(user.id, user.role),
        token_type="bearer",
        expires_in=settings.jwt_access_token_expire_minutes * 60,
    )



@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("10/minute")
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    validate_csrf(request)

    refresh_token = request.cookies.get("refresh_token")

    if refresh_token:
        session = await db.scalar(
            select(RefreshSession)
            .where(
                RefreshSession.token_hash
                == hash_refresh_token(refresh_token)
            )
            .with_for_update()
        )

        if session is not None and session.revoked_at is None:
            session.revoked_at = datetime.now(timezone.utc)

            try:
                await db.commit()
            except Exception:
                await db.rollback()
                raise

    clear_refresh_cookie(response)
    clear_csrf_cookie(response)

    response.status_code = status.HTTP_204_NO_CONTENT
    return response

@router.get("/me", response_model=UserResponse)
async def get_me(
    _: HTTPAuthorizationCredentials | None = Depends(bearer),
    user: User = Depends(get_current_user),
):
    return UserResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        role=user.role,
    )
