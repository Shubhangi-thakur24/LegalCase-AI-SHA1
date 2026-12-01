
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
