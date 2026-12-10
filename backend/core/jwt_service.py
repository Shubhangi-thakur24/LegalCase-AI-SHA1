
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt

from backend.core.config import get_settings


def create_access_token(user_id: UUID, role: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "role": role,
            "type": "access",
            "iat": now,
            "exp": now + timedelta(
                minutes=getattr(settings, "jwt_access_token_expire_minutes")
            ),
        },
        getattr(settings, "jwt_secret_key"),
        algorithm=getattr(settings, "jwt_algorithm"),
    )
def decode_access_token(token: str) -> dict:
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["sub", "exp", "iat", "type"]},
    )

    if payload["type"] != "access":
        raise jwt.InvalidTokenError("Invalid token type")

    issued_at = datetime.fromtimestamp(float(payload["iat"]), timezone.utc)
    if datetime.now(timezone.utc) - issued_at > timedelta(
        minutes=settings.jwt_access_token_expire_minutes
    ):
        raise jwt.ExpiredSignatureError("Access token expired")

    UUID(payload["sub"])
    return payload
