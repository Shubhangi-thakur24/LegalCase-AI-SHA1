
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from backend.core.config import get_settings


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def refresh_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(
        days=get_settings().jwt_refresh_token_expire_days
    )


def refresh_session_expired(
    expires_at: datetime, created_at: datetime, now: datetime | None = None
) -> bool:
    now = now or datetime.now(timezone.utc)
    expires_at = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=timezone.utc)
    created_at = created_at if created_at.tzinfo else created_at.replace(tzinfo=timezone.utc)
    idle_limit = timedelta(days=get_settings().jwt_refresh_token_expire_days)
    return expires_at <= now or created_at + idle_limit <= now
