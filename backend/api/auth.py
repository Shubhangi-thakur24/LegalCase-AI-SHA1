from pathlib import Path
import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Literal, cast
from urllib.parse import quote
from uuid import uuid4, UUID
import hashlib
import logging
import secrets

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.dependencies import bearer, get_current_user, require_super_admin, SUPER_ADMIN_ROLE
from backend.core.email import send_password_reset_email, send_verification_email
from backend.core.jwt_service import create_access_token, decode_access_token
from backend.core.rate_limit import limiter
from backend.core.sms import _is_dev_preview, send_sms_otp
from backend.core.refresh_tokens import (
    generate_refresh_token,
    hash_refresh_token,
    refresh_expiry,
)
from backend.core.security import hash_password, password_is_in_use, verify_password
from backend.database.models import (
    AuditLog,
    Case,
    CaseAccess,
    Document,
    PhoneVerification,
    RefreshSession,
    User,)
from backend.database.session import get_db
from backend.documents.storage import AVATARS_DIR, delete_document_storage, store_upload
from backend.documents.validator import validate_upload_file
from backend.schemas.auth import (
    EmailOTPRequest,
    FirebaseLoginRequest,
    ForgotPasswordRequest,
    LoginRequest,
    PatchProfileRequest,
    PhoneOTPVerifyRequest,
    PhoneNumberRequest,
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
    issue_phone_otp,
    issue_verification_credentials,
    mark_reset_token_used,
    verify_email_code,
    verify_password_reset_token,
    verify_phone_otp,
    verify_verification_token,
)

logger = logging.getLogger(__name__)


router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


class DeleteAccountRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    confirmation: str = Field(min_length=1, max_length=40)
    password: str | None = Field(default=None, max_length=256)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("5/minute")
async def delete_account(
    request: Request,
    payload: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    if payload.confirmation != "DELETE MY ACCOUNT":
        raise HTTPException(status_code=400, detail="Type DELETE MY ACCOUNT to confirm.")
    if not current_user.firebase_uid and not verify_password(payload.password or "", current_user.password_hash):
        raise HTTPException(status_code=401, detail="Your password is required to delete this account.")

    doc_owner_col = getattr(Document, "owner_id", None) or getattr(Document, "uploaded_by")
    doc_path_col = getattr(Document, "storage_path", None) or getattr(Document, "file_path")

    owned_case_ids = (await db.scalars(select(Case.id).where(Case.owner_id == current_user.id))).all()
    documents = (await db.execute(select(Document.id, doc_path_col, Document.case_id).where(
        (doc_owner_col == current_user.id) | Document.case_id.in_(owned_case_ids)
    ))).all()

    avatar = current_user.avatar_url
    qdrant = getattr(request.app.state, "qdrant_client", None)
    if documents and qdrant is None:
        raise HTTPException(status_code=503, detail="Document search storage is unavailable. Your account remains active; retry after services recover.")
    if qdrant:
        try:
            from backend.vectorstore.qdrant_service import delete_document_chunks
            for document_id, _, case_id in documents:
                await delete_document_chunks(qdrant, document_id, case_id)
        except Exception as exc:
            logger.warning("Document vector cleanup failed (%s); account deletion stopped.", type(exc).__name__)
            raise HTTPException(status_code=503, detail="Document search data could not be removed. Your account remains active; retry later.") from None
    if get_settings().neo4j_enabled:
        try:
            from backend.knowledge_graph.repository import KnowledgeGraphRepository
            await KnowledgeGraphRepository().delete_case_material(
                [str(case_id) for case_id in owned_case_ids],
                [str(document_id) for document_id, _, _ in documents],
            )
        except Exception as exc:
            logger.warning("Knowledge graph cleanup failed (%s); account deletion stopped.", type(exc).__name__)
            raise HTTPException(status_code=503, detail="Knowledge graph data could not be removed. Your account remains active; retry later.") from None

    try:
        await db.execute(delete(CaseAccess).where(CaseAccess.granted_by == current_user.id))
        await db.execute(delete(Document).where(
            (Document.owner_id == current_user.id) | Document.case_id.in_(owned_case_ids)
        ))
        await db.delete(current_user)
        if current_user.firebase_uid:
            try:
                from firebase_admin import auth as firebase_auth
                from backend.core.firebase_admin import get_firebase_app
                await asyncio.to_thread(firebase_auth.delete_user, current_user.firebase_uid, app=get_firebase_app())
            except firebase_auth.UserNotFoundError:
                pass
            except Exception as exc:
                await db.rollback()
                logger.warning("Firebase account deletion failed (%s).", type(exc).__name__)
                raise HTTPException(status_code=503, detail="The linked sign-in account could not be removed. No LegalCase data was deleted.") from None
        await db.commit()
    except HTTPException:
        raise
    except Exception:
        await db.rollback()
        logger.exception("Account deletion transaction failed for user %s.", current_user.id)
        raise HTTPException(status_code=500, detail="Account deletion did not complete. Contact support before retrying.") from None

    for _, path, _ in documents:
        try:
            delete_document_storage(path)
        except Exception as exc:
            logger.warning("Document storage cleanup failed (%s).", type(exc).__name__)
    if avatar:
        safe_avatar = Path(avatar).name
        if safe_avatar == avatar and Path(safe_avatar).suffix.lower() in AVATAR_EXTENSIONS:
            (AVATARS_DIR / safe_avatar).unlink(missing_ok=True)
    try:
        from backend.api.library_media import delete_user_library_media
        delete_user_library_media(str(current_user.id))
    except Exception as exc:
        logger.warning("Library media cleanup failed (%s).", type(exc).__name__)

    resp = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_refresh_cookie(resp)
    clear_csrf_cookie(resp)
    return resp


def _weak_password_error() -> HTTPException:
    message = "Weak password. Choose a stronger one."
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail={
            "code": "weak_password",
            "message": message,
            "errors": {"password": message},
        },
    )


def _user_response(user: User, *, is_new_user: bool = False) -> UserResponse:
    """Format a User ORM instance into a UserResponse schema."""
    return UserResponse(
        id=str(user.id),
        email=user.email,
        pending_email=user.pending_email,
        full_name=user.full_name,
        role=user.role,
        phone=user.phone,
        avatar_url=user.avatar_url,
        platform_goal=getattr(user, "platform_goal", None),
        professional_role=user.professional_role,
        role_detail=user.role_detail,
        linkedin_url=user.linkedin_url,
        is_verified=bool(getattr(user, "is_verified", False)),
        is_new_user=is_new_user,
        has_firebase_login=bool(user.firebase_uid),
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
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    email = str(payload.email).lower()
    verified_phone = None

    existing_user = await db.scalar(
        select(User.id).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    if await password_is_in_use(db, payload.password):
        raise _weak_password_error()

    # Verify phone verification proof only after password checks pass so failed
    # submissions do not consume a valid one-time proof.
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

    hashed_pw = await asyncio.to_thread(hash_password, payload.password)
    user = User(
        email=email,
        password_hash=hashed_pw,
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

    return RegisterResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        phone=user.phone,
        avatar_url=user.avatar_url,
        is_verified=bool(getattr(user, "is_verified", False)),
        is_new_user=True,
        access_token=None,
        token_type="bearer",
        expires_in=None,
    )


LOGIN_LOCKOUT_MAX_ATTEMPTS = 5
LOGIN_LOCKOUT_WINDOW_SECONDS = 15 * 60


def _login_lockout_key(email: str) -> str:
    digest = hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()
    return f"auth:login:failed:{digest}"


@router.post("/login", response_model=TokenResponse)
@limiter.limit("15/minute")
async def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    email = str(payload.email).lower()
    lockout_key = _login_lockout_key(email)
    redis_client = getattr(request.app.state, "redis_client", None)

    if redis_client is not None:
        try:
            attempts = await redis_client.get(lockout_key)
            if attempts is not None and int(attempts) >= LOGIN_LOCKOUT_MAX_ATTEMPTS:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many failed sign-in attempts. Try again in a few minutes.",
                )
        except HTTPException:
            raise
        except Exception as exc:
            logger.warning("Login lockout check failed (%s); continuing without per-account lockout.", type(exc).__name__)
            redis_client = None

    user = await db.scalar(
        select(User).where(User.email == email)
    )

    stored_hash = user.password_hash if user is not None else None
    password_valid = await asyncio.to_thread(verify_password, payload.password, stored_hash)

    if user is None or not password_valid:
        if redis_client is not None:
            try:
                new_count = await redis_client.incr(lockout_key)
                if new_count == 1:
                    await redis_client.expire(lockout_key, LOGIN_LOCKOUT_WINDOW_SECONDS)
            except Exception as exc:
                logger.warning("Login failure counter update failed (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if redis_client is not None:
        try:
            await redis_client.delete(lockout_key)
        except Exception as exc:
            logger.warning("Login failure counter reset failed (%s).", type(exc).__name__)

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )

    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "email_not_verified",
                "message": "Verify your email before signing in.",
            },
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


@router.get("/firebase-config")
async def get_firebase_web_config():
    """Return non-secret Firebase Web SDK config when configured in backend env."""
    settings = get_settings()
    api_key = (settings.firebase_api_key or "").strip()
    auth_domain = (settings.firebase_auth_domain or "").strip()
    project_id = (settings.firebase_project_id or settings.firebase_admin_project_id or "").strip()
    if not (api_key and auth_domain and project_id):
        return {"configured": False, "config": None}
    config: dict[str, str] = {
        "apiKey": api_key,
        "authDomain": auth_domain,
        "projectId": project_id,
    }
    optional_fields = {
        "storageBucket": settings.firebase_storage_bucket,
        "messagingSenderId": settings.firebase_messaging_sender_id,
        "appId": settings.firebase_app_id,
        "measurementId": settings.firebase_measurement_id,
    }
    for key, val in optional_fields.items():
        if val and val.strip():
            config[key] = val.strip()
    return {"configured": True, "config": config}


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
        claims = await asyncio.to_thread(verify_firebase_id_token, id_token)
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

    created_new_user = False
    if user is None:
        # 3. New user: create account from verified Firebase identity.
        created_new_user = True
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
        user=_user_response(user, is_new_user=created_new_user),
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

    expires_at = (
        session.expires_at
        if session.expires_at.tzinfo is not None
        else session.expires_at.replace(tzinfo=timezone.utc)
    )
    if expires_at <= now:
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

    if not user.is_verified:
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
    user = await db.scalar(select(User).where((User.email == target_email) | (User.pending_email == target_email)))
    already_verified = False

    if user is not None:
        if user.pending_email and user.pending_email.lower() == target_email.lower():
            if await db.scalar(select(User.id).where(User.email == target_email, User.id != user.id)):
                raise HTTPException(status_code=409, detail="That e-mail address is already in use.")
            user.email, user.pending_email = target_email.lower(), None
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
    env = str(getattr(settings, "environment", "development")).strip().lower()
    if env == "production":
        return False
    explicitly_enabled = bool(getattr(settings, "auth_delivery_preview_enabled", False))
    if explicitly_enabled:
        return True
    # Only plain local development may fall back to preview mode just because
    # SMTP isn't configured. Any other non-production environment (staging,
    # test, etc.) must opt in explicitly via AUTH_DELIVERY_PREVIEW_ENABLED.
    if env == "development":
        smtp_missing = not bool(getattr(settings, "smtp_host", None))
        return smtp_missing
    return False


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
    if user is None:
        # Uniform response: never reveal whether the address exists
        return {"sent": True}

    already_verified = bool(getattr(user, "is_verified", False))
    code, token, expires_at = await issue_verification_credentials(email)
    await send_verification_email(email, code, token)

    response_data: dict[str, Any] = {"sent": True}

    if _is_delivery_preview_enabled():
        response_data["delivery"] = {
            "channel": "preview",
            "code": code,
            "link": f"/verify-account?token={quote(token, safe='')}&email={quote(email, safe='')}",
            "expiresAt": expires_at.isoformat(),
        }

    return response_data


@router.post("/send-email-otp")
@limiter.limit("10/minute")
async def send_email_otp(
    request: Request,
    payload: EmailOTPRequest,
    db: AsyncSession = Depends(get_db),
):
    """Send a 6-digit email OTP in real time. Privacy-preserving: always returns accepted."""
    email = str(payload.email).lower().strip()
    code, _token, _expires = await issue_verification_credentials(email)
    try:
        await send_verification_email(email, code, _token)
    except Exception as exc:
        logger.exception("Failed to send email OTP to %s", email)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to send verification email. Please try again.",
        ) from exc

    response_data: dict[str, Any] = {"accepted": True}

    if _is_delivery_preview_enabled():
        response_data["delivery"] = {
            "channel": "preview",
            "code": code,
            "expiresAt": (_expires or _now() + timedelta(hours=24)).isoformat(),
        }

    return response_data


@router.post("/send-phone-otp")
@limiter.limit("10/minute")
async def send_phone_otp(
    request: Request,
    payload: PhoneNumberRequest,
):
    """Send a 6-digit SMS OTP in real time. Privacy-preserving: always returns accepted."""
    code, expires_at = await issue_phone_otp(payload.phone)
    delivery = await send_sms_otp(payload.phone, code)

    response_data: dict[str, Any] = {
        "accepted": True,
        "delivery": {
            "channel": delivery["channel"],
            "expiresAt": expires_at.isoformat(),
        },
    }

    if _is_dev_preview():
        response_data["delivery"]["code"] = delivery.get("code")

    return response_data


@router.post("/verify-phone-otp")
@limiter.limit("15/minute")
async def verify_phone_otp_endpoint(
    request: Request,
    payload: PhoneOTPVerifyRequest,
    db: AsyncSession = Depends(get_db),
):
    """Verify a 6-digit phone OTP and optionally register the phone on the account."""
    ok, error_msg = await verify_phone_otp(payload.phone, payload.otp)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=error_msg)

    return {"verified": True, "phone": payload.phone}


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

    if await password_is_in_use(db, new_password):
        raise _weak_password_error()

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
        current_user.full_name = payload.full_name.strip()
    if payload.email is not None and str(payload.email).lower() != current_user.email.lower():
        if current_user.firebase_uid:
            raise HTTPException(status_code=409, detail="Update this email through your identity provider first.")
        pending = str(payload.email).lower()
        if await db.scalar(select(User.id).where(User.email == pending, User.id != current_user.id)):
            raise HTTPException(status_code=409, detail="That e-mail address is already in use.")
        current_user.pending_email = pending
        code, token, _ = await issue_verification_credentials(pending)
        await send_verification_email(pending, code, token)
    if payload.professional_role is not None:
        current_user.professional_role = payload.professional_role
    if payload.platform_goal is not None:
        current_user.platform_goal = payload.platform_goal.strip()
    if payload.role_detail is not None:
        current_user.role_detail = payload.role_detail.strip() or None
    if payload.linkedin_url is not None:
        current_user.linkedin_url = payload.linkedin_url.strip() or None

    try:
        await db.commit()
        await db.refresh(current_user)
    except IntegrityError:
        await db.rollback()
        if payload.email is not None:
            raise HTTPException(status_code=409, detail="That e-mail address is already in use.")
        raise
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
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: AsyncSession = Depends(get_db),
):
    id_token = payload.id_token or payload.firebase_id_token
    if not id_token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID token is required")

    try:
        phone = await asyncio.to_thread(verify_firebase_phone_token, id_token)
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

    if credentials and credentials.credentials:
        try:
            claims = decode_access_token(credentials.credentials)
            user_id = claims.get("sub")
            if user_id:
                current_user = await db.scalar(select(User).where(User.id == user_id))
                if current_user is not None:
                    current_user.phone = phone
        except Exception:
            pass

    await db.commit()
    return {"verified": True, "phone": phone, "phone_verification_proof": proof}


# ---------------------------------------------------------------------------
# Super-admin: user management
# ---------------------------------------------------------------------------

ASSIGNABLE_ROLES = {"USER", "REVIEWER", "ADVOCATE", "RESEARCHER", "COUNSEL", "INDIVIDUAL", "ADMIN", "SUPER_ADMIN"}


class SetRoleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    role: str = Field(min_length=1, max_length=20)

    @field_validator("role")
    @classmethod
    def _validate_role(cls, v: str) -> str:
        normalized = v.strip().upper()
        if normalized not in ASSIGNABLE_ROLES:
            raise ValueError(f"Role must be one of: {', '.join(sorted(ASSIGNABLE_ROLES))}")
        return normalized


@router.get("/admin/users")
@limiter.limit("30/minute")
async def list_all_users(
    request: Request,
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    """Super-admin: list all platform users with pagination."""
    from sqlalchemy import asc
    offset = (page - 1) * page_size
    total = (await db.execute(select(func.count()).select_from(User))).scalar() or 0
    users = (await db.execute(select(User).order_by(asc(User.created_at)).offset(offset).limit(page_size))).scalars().all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_user_response(u) for u in users],
    }


@router.patch("/admin/users/{user_id}/role")
@limiter.limit("20/minute")
async def set_user_role(
    request: Request,
    user_id: UUID,
    payload: SetRoleRequest,
    admin_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    """Super-admin: assign or change another user's role."""
    if user_id == admin_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Super administrator cannot modify their own role.",
        )
    target = await db.scalar(select(User).where(User.id == user_id))
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    old_role = target.role
    target.role = payload.role
    db.add(
        AuditLog(
            user_id=admin_user.id,
            action="user_role_updated",
            resource_type="user",
            resource_id=str(target.id),
            details={"previous_role": old_role, "new_role": payload.role},
        )
    )
    await db.commit()
    await db.refresh(target)
    return _user_response(target)


@router.patch("/admin/users/{user_id}/activate")
@limiter.limit("20/minute")
async def set_user_active(
    request: Request,
    user_id: UUID,
    is_active: bool = Query(...),
    admin_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    """Super-admin: activate or deactivate an account and revoke sessions on deactivation."""
    if user_id == admin_user.id and not is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Super administrator cannot deactivate their own account.",
        )
    target = await db.scalar(select(User).where(User.id == user_id))
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    old_status = target.is_active
    target.is_active = is_active
    if not is_active:
        await db.execute(
            update(RefreshSession)
            .where(
                RefreshSession.user_id == target.id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(timezone.utc))
            .execution_options(synchronize_session=False)
        )
    db.add(
        AuditLog(
            user_id=admin_user.id,
            action="user_status_updated",
            resource_type="user",
            resource_id=str(target.id),
            details={
                "previous_status": old_status,
                "new_status": is_active,
                "sessions_revoked": not is_active,
            },
        )
    )
    await db.commit()
    await db.refresh(target)
    return _user_response(target)
