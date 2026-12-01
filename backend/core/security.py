
import asyncio
import hashlib
import hmac
import re
import secrets
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError


password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


_DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))


def verify_password(password: str, hashed_password: str | None) -> bool:
    """Verify a password against a stored hash, paying dummy Argon2id cost when absent."""
    if not hashed_password:
        try:
            password_hash.verify(password, _DUMMY_PASSWORD_HASH)
        except (UnknownHashError, ValueError, TypeError):
            pass
        return False

    try:
        return password_hash.verify(password, hashed_password)
    except (UnknownHashError, ValueError, TypeError):
        return False


def is_strong_password(password: str) -> bool:
    return (
        len(password) >= 10
        and re.search(r"[a-z]", password) is not None
        and re.search(r"[A-Z]", password) is not None
        and re.search(r"[0-9]", password) is not None
        and re.search(r"[^A-Za-z0-9]", password) is not None
        and re.search(r"(.)\1{2,}", password) is None
        and re.match(r"^(?:password|legalcase|legal|123456)", password, re.IGNORECASE) is None
    )


async def password_is_in_use(
    db: AsyncSession,
    password: str,
    *,
    exclude_user_id: UUID | None = None,
) -> bool:
    from backend.database.models import User

    if db.get_bind().dialect.name == "postgresql":
        lock_key = int.from_bytes(
            hmac.new(
                get_settings().jwt_secret_key.encode(),
                password.encode(),
                hashlib.sha256,
            ).digest()[:8],
            "big",
            signed=True,
        )
        await db.execute(
            text("SELECT pg_advisory_xact_lock(:lock_key)"),
            {"lock_key": lock_key},
        )

    query = select(User.password_hash)
    if exclude_user_id is not None:
        query = query.where(User.id != exclude_user_id)
    hashes = (await db.scalars(query)).all()
    # shortcut: legacy salted hashes require a linear scan; use a fingerprint index if this becomes slow.
    return await asyncio.to_thread(
        any,
        (verify_password(password, hashed) for hashed in hashes),
    )
