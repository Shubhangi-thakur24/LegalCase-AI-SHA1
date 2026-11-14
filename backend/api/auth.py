from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Literal, cast
from urllib.parse import quote
from uuid import uuid4
import hashlib
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.dependencies import bearer, get_current_user
from backend.core.email import send_password_reset_email, send_verification_email
from backend.core.jwt_service import create_access_token
from backend.core.rate_limit import limiter
from backend.core.refresh_tokens import (
    generate_refresh_token,
    hash_refresh_token,
    refresh_expiry,
)
from backend.core.security import hash_password, verify_password
from backend.database.models import PhoneVerification, RefreshSession, User
from backend.database.session import get_db
from backend.documents.storage import AVATARS_DIR, store_upload
from backend.documents.validator import validate_upload_file
from backend.schemas.auth import (
    FirebaseLoginRequest,
    ForgotPasswordRequest,
    LoginRequest,
    PatchProfileRequest,
    RefreshResponse,
    RegisterRequest,
    RegisterResponse,
    ResetPasswordRequest,
    ResendVerificationRequest,
    TokenResponse,
    UserResponse,
    VerifyEmailRequest,
)

from backend.core.firebase_admin import verify_firebase_id_token, verify_firebase_phone_token
from backend.core.csrf import (
    clear_csrf_cookie,
    generate_csrf_token,
    set_csrf_cookie,
    validate_csrf,
)
from backend.core.auth_tokens import (
    create_password_reset_token,
    create_verification_token,
    issue_verification_credentials,
    mark_reset_token_used,
    verify_email_code,
    verify_password_reset_token,
    verify_verification_token,
)


router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _user_response(user: User) -> UserResponse:
    """Format a User ORM instance into a UserResponse schema."""
    return UserResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        phone=user.phone,
        avatar_url=user.avatar_url,
        platform_goal=getattr(user, "platform_goal", None),
        is_verified=bool(getattr(user, "is_verified", False)),
    )


def set_refresh_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        httponly=settings.cookie_http_only,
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
        key=settings.cookie_name,
        httponly=settings.cookie_http_only,
        secure=settings.cookie_secure,
        samesite=cast(
            Literal["lax", "strict", "none"],
            settings.cookie_samesite,
        ),
        path="/api/v1/auth",
    )


def _now() -> datetime:
    return datetime.now(timezone.utc)


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("20/minute")
async def register(
    request: Request,
    response: Response,
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    email = str(payload.email).lower()
    verified_phone = None

    # Verify phone verification proof if provided.
    if payload.phone_verification_proof:
        proof_hash = hashlib.sha256(payload.phone_verification_proof.encode()).hexdigest()
        rec = await db.scalar(
            select(PhoneVerification)
            .where(PhoneVerification.proof_hash == proof_hash)
            .with_for_update()
        )
        now = datetime.now(timezone.utc)
        if rec is None or rec.consumed_at is not None or rec.expires_at < now:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired phone verification")
        if payload.phone and rec.phone != payload.phone:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Phone number mismatch")
        rec.consumed_at = now
        verified_phone = rec.phone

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
        phone=verified_phone,
        is_verified=False,
    )

    db.add(user)

    try:
        await db.commit()
        await db.refresh(user)
    except IntegrityError as exc:
        await db.rollback()
        err_msg = str(getattr(exc, "orig", exc)).lower()
        detail = "Email is already registered"
        if verified_phone and (
            "phone" in err_msg
            or await db.scalar(select(User.id).where(User.phone == verified_phone)) is not None
        ):
            detail = "Phone number is already registered"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        ) from None

    # Prepare and dispatch email verification credentials for the new user
    verif_code, verif_token, _verif_exp = await issue_verification_credentials(email)
    await send_verification_email(email, verif_code, verif_token)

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
        set_refresh_cookie(response, refresh_token)
        csrf_token = generate_csrf_token()
        set_csrf_cookie(response, csrf_token)
    except Exception:
        await db.rollback()
        access_token = None

    return RegisterResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        phone=user.phone,
        avatar_url=user.avatar_url,
        is_verified=bool(getattr(user, "is_verified", False)),
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.jwt_access_token_expire_minutes * 60 if access_token else None,
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("15/minute")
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

    stored_hash = user.password_hash if user is not None else None
    password_valid = verify_password(payload.password, stored_hash)

    if user is None or not password_valid:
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
        user=_user_response(user),
    )


@router.post("/firebase-login", response_model=TokenResponse)
@limiter.limit("15/minute")
async def firebase_login(
    request: Request,
    response: Response,
    payload: FirebaseLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """Verify a Firebase ID token and issue a backend session."""
    settings = get_settings()
    id_token = payload.id_token or payload.firebase_id_token
    if not id_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Firebase ID token is required",
        )

    try:
        claims = verify_firebase_id_token(id_token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid Firebase ID token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    firebase_uid = claims["firebase_uid"]
    raw_email = str((claims.get("email") or "")).strip().lower()
    account_email = raw_email or f"{firebase_uid}@firebase.auth"
    display_name = claims.get("name") or (account_email.split("@")[0] if account_email else "User")
    email_verified = bool(claims.get("email_verified", False))

    mode = (payload.mode or "").strip().lower()

    # 1. Primary lookup strictly by immutable Firebase UID
    user = await db.scalar(
        select(User).where(User.firebase_uid == firebase_uid)
    )

    # 2. Fall back to email lookup ONLY when Firebase reports a verified real email
    if user is None and raw_email:
        if email_verified:
            candidate = await db.scalar(
                select(User).where(User.email == raw_email)
            )
            if candidate is not None:
                if candidate.firebase_uid is not None and candidate.firebase_uid != firebase_uid:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="This e-mail is already linked to a different Firebase account.",
                    )
                user = candidate
        else:
            existing_id = await db.scalar(
                select(User.id).where(User.email == raw_email)
            )
            if existing_id is not None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Verified email is required to sign in or link this account.",
                )

    # If login mode requested and account does not exist:
    # Auto-provision verified Google/Firebase accounts seamlessly
    if mode == "login" and user is None:
        if not email_verified or not raw_email:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "account_not_found",
                    "message": f"No account found for {account_email}. Please register first.",
                    "email": account_email,
                    "full_name": display_name,
                },
            )

    if user is not None:
        if user.firebase_uid is not None and user.firebase_uid != firebase_uid:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This e-mail is already linked to a different Firebase account.",
            )
        needs_commit = False
        if user.firebase_uid is None:
            if not email_verified or not raw_email:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Verified email is required to link this account.",
                )
            user.firebase_uid = firebase_uid
            needs_commit = True
        if email_verified and not getattr(user, "is_verified", False):
            user.is_verified = True
            needs_commit = True
        if not user.full_name and display_name:
            user.full_name = display_name
            needs_commit = True
        if needs_commit:
            try:
                await db.commit()
                await db.refresh(user)
            except IntegrityError:
                await db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Firebase UID is already linked to another account.",
                ) from None

    if user is None:
        # 3. New user: create account from verified Firebase identity.
        user = User(
            email=account_email,
            password_hash=hash_password(secrets.token_urlsafe(32)),
            full_name=display_name,
            role="USER",
            phone=None,
            firebase_uid=firebase_uid,
            is_active=True,
            is_verified=email_verified,
        )
        db.add(user)
        try:
            await db.commit()
            await db.refresh(user)
        except IntegrityError:
            await db.rollback()
            # Race: recover only if another request created this exact firebase_uid.
            user = await db.scalar(
                select(User).where(User.firebase_uid == firebase_uid)
            )
            if user is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Unable to create account. Please try again.",
                ) from None

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )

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
        user=_user_response(user),
    )


def _refresh_unauthorized_response() -> JSONResponse:
    """Return a 401 response that clears auth cookies so headers are not discarded."""
    err_response = JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={"detail": "Invalid or expired refresh token"},
    )
    clear_refresh_cookie(err_response)
    clear_csrf_cookie(err_response)
    return err_response


@router.post("/refresh", response_model=RefreshResponse)
@limiter.limit("15/minute")
async def refresh_access_token(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    validate_csrf(request)
    refresh_token = request.cookies.get(settings.cookie_name)

    if not refresh_token:
        return _refresh_unauthorized_response()

    token_hash = hash_refresh_token(refresh_token)

    session = await db.scalar(
        select(RefreshSession)
        .where(RefreshSession.token_hash == token_hash)
        .with_for_update()
    )

    if session is None:
        return _refresh_unauthorized_response()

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
        return _refresh_unauthorized_response()

    if session.expires_at <= now:
        session.revoked_at = now
        await db.commit()
        return _refresh_unauthorized_response()

    user = await db.scalar(
        select(User).where(User.id == session.user_id)
    )

    if user is None or not user.is_active:
        session.revoked_at = now
        await db.commit()
        return _refresh_unauthorized_response()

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
@limiter.limit("15/minute")
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    validate_csrf(request)
    settings = get_settings()

    refresh_token = request.cookies.get(settings.cookie_name)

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


@router.post("/verify-email")
@limiter.limit("15/minute")
async def verify_email(
    request: Request,
    payload: VerifyEmailRequest,
    db: AsyncSession = Depends(get_db),
):
    """Verify an email verification code or signed token."""
    code = payload.code
    token = payload.token
    email = payload.email

    target_email: str | None = None

    if token:
        # Cryptographically signed token verification (link)
        verified_email = await verify_verification_token(token)
        if not verified_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This verification link is invalid or has expired. Please request a new one.",
            )
        target_email = verified_email
    elif code and email:
        # 6-digit code verification
        ok, error_msg = await verify_email_code(str(email), code)
        if not ok:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_msg,
            )
        target_email = str(email).lower()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A verification code and email or a verification token is required.",
        )

    # Persist the verification in the database
    user = await db.scalar(select(User).where(User.email == target_email))
    already_verified = False

    if user is not None:
        already_verified = bool(getattr(user, "is_verified", False))
        user.is_verified = True
        try:
            await db.commit()
            await db.refresh(user)
        except Exception:
            await db.rollback()
            raise

    return {
        "verified": True,
        "alreadyVerified": already_verified,
        "email": target_email,
        "user": _user_response(user) if user else None,
    }


def _is_delivery_preview_enabled() -> bool:
    settings = get_settings()
    is_non_prod = str(getattr(settings, "environment", "development")).strip().lower() != "production"
    explicitly_enabled = bool(getattr(settings, "auth_delivery_preview_enabled", False))
    smtp_missing = not bool(getattr(settings, "smtp_host", None))
    return is_non_prod and (explicitly_enabled or smtp_missing)


@router.post("/resend-verification")
@limiter.limit("15/minute")
async def resend_verification(
    request: Request,
    payload: ResendVerificationRequest,
    db: AsyncSession = Depends(get_db),
):
    """Resend an email verification code or link. Privacy-preserving."""
    email = str(payload.email).lower().strip()
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An e-mail address is required.",
        )

    user = await db.scalar(select(User).where(User.email == email))
    if user is None or getattr(user, "is_verified", False):
        # Uniform response: never reveal whether the address exists or is verified
        return {"sent": True}

    code, token, expires_at = await issue_verification_credentials(email)
    await send_verification_email(email, code, token)

    if _is_delivery_preview_enabled():
        return {
            "sent": True,
            "delivery": {
                "channel": "preview",
                "code": code,
                "link": f"/verify-account?token={quote(token, safe='')}&email={quote(email, safe='')}",
                "expiresAt": expires_at.isoformat(),
            },
        }
    return {"sent": True}


@router.post("/forgot-password")
@limiter.limit("15/minute")
async def forgot_password(
    request: Request,
    payload: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    """Request a password reset link. Always succeeds (privacy-preserving)."""
    email = str(payload.email).lower().strip()
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An e-mail address is required.",
        )

    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        # Privacy-preserving: never reveal whether an address is registered
        return {"accepted": True}

    reset_token = create_password_reset_token(email)
    expires_at = _now() + timedelta(hours=1)
    await send_password_reset_email(email, reset_token)

    if _is_delivery_preview_enabled():
        return {
            "accepted": True,
            "delivery": {
                "channel": "preview",
                "token": reset_token,
                "link": f"/reset-password?token={quote(reset_token, safe='')}",
                "expiresAt": expires_at.isoformat(),
            },
        }
    return {"accepted": True}


@router.post("/reset-password")
@limiter.limit("15/minute")
async def reset_password(
    request: Request,
    response: Response,
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    """Reset password using a valid cryptographic reset token."""
    token = payload.token
    new_password = payload.new_password

    if not token or not new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A reset token and new password are required.",
        )

    email = await verify_password_reset_token(token)
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="That reset link is invalid, expired, or has already been used. Please request a fresh link.",
        )

    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="That reset link is not valid.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )

    if not await mark_reset_token_used(token):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="That reset link is invalid, expired, or has already been used. Please request a fresh link.",
        )

    user.password_hash = hash_password(new_password)
    user.is_verified = True

    # Invalidate all existing refresh sessions for this user for security
    now = datetime.now(timezone.utc)
    await db.execute(
        update(RefreshSession)
        .where(RefreshSession.user_id == user.id)
        .where(RefreshSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )

    try:
        await db.commit()
        await db.refresh(user)
    except Exception:
        await db.rollback()
        raise

    # Create fresh authenticated session for immediate login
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

    return {
        "reset": True,
        "user": _user_response(user),
        "access_token": access_token,
    }


@router.get("/me", response_model=UserResponse)
async def get_me(
    _: HTTPAuthorizationCredentials | None = Depends(bearer),
    user: User = Depends(get_current_user),
):
    return _user_response(user)


@router.patch("/me", response_model=UserResponse)
async def patch_profile(
    payload: PatchProfileRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update the authenticated user's profile."""
    if payload.full_name is not None:
        current_user.full_name = payload.full_name
    if payload.role is not None:
        current_user.role = payload.role.strip().upper()
    if payload.platform_goal is not None:
        current_user.platform_goal = payload.platform_goal.strip()

    try:
        await db.commit()
        await db.refresh(current_user)
    except Exception:
        await db.rollback()
        raise

    return _user_response(current_user)


AVATAR_EXTENSIONS = {".png", ".jpg", ".jpeg"}


@router.post("/avatar")
async def upload_avatar(
    request: Request,
    file: UploadFile,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload a profile picture for the authenticated user."""
    validate_csrf(request)

    # Validate file type and size using existing document validator
    extension, size = await validate_upload_file(file)

    if extension not in AVATAR_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only PNG and JPEG images are allowed for profile pictures.",
        )

    old_avatar = current_user.avatar_url
    # Store the avatar isolated from case documents
    stored = await store_upload(file, target_dir=AVATARS_DIR)

    # Update the user's avatar URL
    current_user.avatar_url = stored.storage_path.name

    try:
        await db.commit()
    except Exception:
        await db.rollback()
        stored.storage_path.unlink(missing_ok=True)
        raise

    if old_avatar and old_avatar != stored.storage_path.name:
        old_safe = Path(old_avatar).name
        if old_safe == old_avatar and Path(old_safe).suffix.lower() in AVATAR_EXTENSIONS:
            (AVATARS_DIR / old_safe).unlink(missing_ok=True)

    return {
        "avatar_url": current_user.avatar_url,
        "filename": stored.original_filename,
        "size_bytes": stored.size_bytes,
    }


@router.get("/avatars/{filename}")
async def get_avatar(
    filename: str,
    current_user: User = Depends(get_current_user),
):
    """Serve the authenticated user's stored profile picture."""
    safe = Path(filename).name
    if safe != filename or not safe or Path(safe).suffix.lower() not in AVATAR_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid avatar name")

    if current_user.avatar_url != safe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Avatar not found")

    avatars_root = AVATARS_DIR.resolve()
    storage_path = (AVATARS_DIR / safe).resolve()
    if storage_path.parent != avatars_root or not storage_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Avatar not found")
    return FileResponse(storage_path)


@router.post("/firebase-phone-verify")
@limiter.limit("15/minute")
async def firebase_phone_verify(
    request: Request,
    payload: FirebaseLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    id_token = payload.id_token or payload.firebase_id_token
    if not id_token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID token is required")

    try:
        phone = verify_firebase_phone_token(id_token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from None

    proof = secrets.token_urlsafe(32)
    proof_hash = hashlib.sha256(proof.encode()).hexdigest()
    rec = PhoneVerification(
        phone=phone,
        proof_hash=proof_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    db.add(rec)
    await db.commit()
    return {"verified": True, "phone": phone, "phone_verification_proof": proof}
