"""Cryptographic token generation and verification for email verification and password reset."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from typing import Any, TypeVar

import jwt
from redis.asyncio import Redis
from redis.exceptions import RedisError

from backend.core.config import get_settings
from backend.core.redis_client import create_redis_client

logger = logging.getLogger(__name__)

T = TypeVar("T")

_VERIFICATION_TTL_SECONDS = 24 * 3600
_PHONE_OTP_TTL_SECONDS = 10 * 60  # 10 minutes for SMS OTPs
MAX_VERIFICATION_ATTEMPTS = 10
_MAX_FALLBACK_ENTRIES = 10_000
_REDIS_RETRY_COOLDOWN_SECONDS = 30.0


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _is_production() -> bool:
    settings = get_settings()
    return str(getattr(settings, "environment", "development")).strip().lower() == "production"


def _is_testing() -> bool:
    settings = get_settings()
    return (
        str(getattr(settings, "environment", "development")).strip().lower() == "testing"
        or os.environ.get("ENVIRONMENT", "").strip().lower() == "testing"
    )


def _email_digest(email: str) -> str:
    return hashlib.sha256(email.lower().strip().encode("utf-8")).hexdigest()


def _phone_digest(phone: str) -> str:
    return hashlib.sha256(phone.strip().encode("utf-8")).hexdigest()


def _vcode_key(email: str) -> str:
    return f"auth:vcode:{_email_digest(email)}"


def _vcode_attempts_key(email: str) -> str:
    return f"auth:vcode_attempts:{_email_digest(email)}"


def _vcode_used_key(code_id: str) -> str:
    return f"auth:vcode_used:{code_id}"


def _pcode_key(phone: str) -> str:
    return f"auth:pcode:{_phone_digest(phone)}"


def _pcode_attempts_key(phone: str) -> str:
    return f"auth:pcode_attempts:{_phone_digest(phone)}"


def _pcode_used_key(code_id: str) -> str:
    return f"auth:pcode_used:{code_id}"


def _used_jti_key(jti: str) -> str:
    return f"auth:used_jti:{jti}"


def _compute_code_hmac(email: str, code: str) -> str:
    settings = get_settings()
    key = settings.jwt_secret_key.encode("utf-8")
    msg = f"{email.lower().strip()}:{code.strip()}".encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


class _InMemoryTokenStore:
    """Bounded TTL-aware async fallback store for non-production environments without Redis."""

    def __init__(self, max_entries: int = _MAX_FALLBACK_ENTRIES) -> None:
        self._max_entries = max_entries
        self._data: OrderedDict[str, tuple[str, float | None]] = OrderedDict()

    def clear(self) -> None:
        self._data.clear()

    def _prune_key(self, key: str, now_mono: float) -> None:
        item = self._data.get(key)
        if item is not None and item[1] is not None and now_mono >= item[1]:
            self._data.pop(key, None)

    def _prune_expired(self, now_mono: float) -> None:
        expired = [k for k, (_, exp) in self._data.items() if exp is not None and now_mono >= exp]
        for key in expired:
            self._data.pop(key, None)

    def _evict_if_full(self) -> None:
        while len(self._data) >= self._max_entries:
            self._data.popitem(last=False)

    async def get(self, key: str) -> str | None:
        now_mono = time.monotonic()
        self._prune_key(key, now_mono)
        item = self._data.get(key)
        if item is None:
            return None
        self._data.move_to_end(key)
        return item[0]

    async def set(self, key: str, value: str, ex: int | None = None, nx: bool = False) -> bool:
        now_mono = time.monotonic()
        self._prune_key(key, now_mono)
        if nx and key in self._data:
            return False
        if key not in self._data and len(self._data) >= self._max_entries:
            self._prune_expired(now_mono)
            self._evict_if_full()
        exp = now_mono + ex if ex is not None else None
        self._data[key] = (str(value), exp)
        self._data.move_to_end(key)
        return True

    async def incr(self, key: str) -> int:
        now_mono = time.monotonic()
        self._prune_key(key, now_mono)
        existing = self._data.get(key)
        if existing is None:
            if len(self._data) >= self._max_entries:
                self._prune_expired(now_mono)
                self._evict_if_full()
            self._data[key] = ("1", None)
            return 1
        next_val = int(existing[0]) + 1
        self._data[key] = (str(next_val), existing[1])
        self._data.move_to_end(key)
        return next_val

    async def expire(self, key: str, seconds: int) -> bool:
        now_mono = time.monotonic()
        self._prune_key(key, now_mono)
        existing = self._data.get(key)
        if existing is None:
            return False
        self._data[key] = (existing[0], now_mono + seconds)
        return True

    async def delete(self, key: str) -> int:
        return 1 if self._data.pop(key, None) is not None else 0


_fallback_store = _InMemoryTokenStore()
_redis_client: Redis | Any | None = None
_redis_retry_after: float = 0.0


def set_redis_client_for_tests(client: Any | None) -> None:
    """Override the Redis client for deterministic tests (pass None to restore default)."""
    global _redis_client, _redis_retry_after
    _redis_client = client
    _redis_retry_after = 0.0


def reset_token_store_for_tests() -> None:
    """Clear in-memory fallback token state and reset Redis cooldown for tests."""
    global _redis_retry_after
    _fallback_store.clear()
    _redis_retry_after = 0.0


def _get_redis_client() -> Any:
    global _redis_client
    if _redis_client is None:
        _redis_client = create_redis_client()
    return _redis_client


async def _with_store(fn: Callable[[Any], Awaitable[T]]) -> T:
    """Execute a token-store operation against Redis, failing closed in production."""
    global _redis_retry_after
    is_prod = _is_production()

    # Fast path for testing when no mock client was explicitly injected
    if not is_prod and _redis_client is None and _is_testing():
        return await fn(_fallback_store)

    if is_prod or time.monotonic() >= _redis_retry_after:
        client = _get_redis_client()
        try:
            return await fn(client)
        except (RedisError, OSError) as exc:
            if is_prod:
                logger.error("Redis unavailable in production for auth token state", exc_info=True)
                raise RuntimeError("Authentication token store is unavailable") from exc
            logger.warning(
                "Redis unavailable (%s); using bounded non-production in-memory token store",
                type(exc).__name__,
            )
            _redis_retry_after = time.monotonic() + _REDIS_RETRY_COOLDOWN_SECONDS

    return await fn(_fallback_store)


async def close_token_store() -> None:
    """Safely close the module-level Redis client to prevent socket/connection leaks."""
    global _redis_client
    if _redis_client is not None:
        try:
            if hasattr(_redis_client, "aclose"):
                await _redis_client.aclose()
        except Exception:
            pass
        _redis_client = None


def generate_six_digit_code() -> str:
    """Generate a random 6-digit numeric verification code."""
    return f"{secrets.randbelow(1_000_000):06d}"


def create_verification_token(email: str, expires_in_hours: int = 24) -> str:
    """Generate a signed, tamper-proof email verification token."""
    settings = get_settings()
    now = _now()
    payload = {
        "sub": email.lower().strip(),
        "type": "verify_email",
        "jti": secrets.token_hex(16),
        "iat": now,
        "exp": now + timedelta(hours=expires_in_hours),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def _decode_typed_token(token: str, expected_type: str) -> dict[str, Any] | None:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "type", "jti"]},
        )
        if payload.get("type") != expected_type:
            return None
        if not payload.get("jti") or not payload.get("sub"):
            return None
        return payload
    except (jwt.PyJWTError, ValueError):
        return None


def _remaining_ttl_seconds(payload: dict[str, Any]) -> int:
    return max(1, int(float(payload["exp"]) - _now().timestamp()))


async def verify_verification_token(token: str) -> str | None:
    """Verify and atomically consume a single-use email verification token."""
    payload = _decode_typed_token(token, "verify_email")
    if payload is None:
        return None

    jti = str(payload["jti"])
    ttl = _remaining_ttl_seconds(payload)

    async def _consume(store: Any) -> bool:
        return bool(await store.set(_used_jti_key(jti), "1", ex=ttl, nx=True))

    if not await _with_store(_consume):
        return None
    return str(payload["sub"]).lower()


def create_password_reset_token(email: str, expires_in_hours: int = 1) -> str:
    """Generate a signed, tamper-proof password reset token."""
    settings = get_settings()
    now = _now()
    payload = {
        "sub": email.lower().strip(),
        "type": "password_reset",
        "jti": secrets.token_hex(16),
        "iat": now,
        "exp": now + timedelta(hours=expires_in_hours),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


async def verify_password_reset_token(token: str) -> str | None:
    """Verify a password reset token and return the email if valid and unused."""
    payload = _decode_typed_token(token, "password_reset")
    if payload is None:
        return None

    jti = str(payload["jti"])

    async def _is_unused(store: Any) -> bool:
        return (await store.get(_used_jti_key(jti))) is None

    if not await _with_store(_is_unused):
        return None
    return str(payload["sub"]).lower()


async def mark_reset_token_used(token: str) -> bool:
    """Atomically consume a password reset token; return False if invalid or already used."""
    payload = _decode_typed_token(token, "password_reset")
    if payload is None:
        return False

    jti = str(payload["jti"])
    ttl = _remaining_ttl_seconds(payload)

    async def _consume(store: Any) -> bool:
        return bool(await store.set(_used_jti_key(jti), "1", ex=ttl, nx=True))

    return await _with_store(_consume)


async def issue_verification_credentials(email: str) -> tuple[str, str, datetime]:
    """Issue a 6-digit code and signed verification token, preserving attempt counters."""
    email_clean = email.lower().strip()
    code = generate_six_digit_code()
    token = create_verification_token(email_clean)
    expires_at = _now() + timedelta(seconds=_VERIFICATION_TTL_SECONDS)

    record = json.dumps(
        {
            "code_id": secrets.token_hex(16),
            "code_hmac": _compute_code_hmac(email_clean, code),
            "expires_at": expires_at.isoformat(),
        }
    )

    async def _save(store: Any) -> None:
        # Intentionally do NOT reset auth:vcode_attempts so resends cannot bypass rate/attempt limits.
        await store.set(_vcode_key(email_clean), record, ex=_VERIFICATION_TTL_SECONDS)

    await _with_store(_save)
    return code, token, expires_at


async def verify_email_code(email: str, code: str) -> tuple[bool, str]:
    """Verify a 6-digit verification code in Redis/store. Returns (success, message)."""
    email_clean = email.lower().strip()
    code_clean = code.strip()

    async def _verify(store: Any) -> tuple[bool, str]:
        raw = await store.get(_vcode_key(email_clean))
        if not raw:
            return False, "No verification code found for this address. Request a new code."

        try:
            record = json.loads(raw)
        except (TypeError, ValueError):
            return False, "No verification code found for this address. Request a new code."

        code_id = str(record.get("code_id", ""))
        code_hmac = str(record.get("code_hmac", ""))
        expires_at_raw = record.get("expires_at")
        if not code_id or not code_hmac or not expires_at_raw:
            return False, "No verification code found for this address. Request a new code."

        if await store.get(_vcode_used_key(code_id)) is not None:
            return False, "This verification code has already been used."

        expires_at = datetime.fromisoformat(str(expires_at_raw))
        now = _now()
        if now > expires_at:
            return False, "This verification code has expired. Request a new code."

        attempts_key = _vcode_attempts_key(email_clean)
        attempts = int(await store.incr(attempts_key))
        if attempts == 1:
            await store.expire(attempts_key, _VERIFICATION_TTL_SECONDS)
        if attempts > MAX_VERIFICATION_ATTEMPTS:
            return False, "Too many failed attempts. Please wait before trying again."

        candidate_hmac = _compute_code_hmac(email_clean, code_clean)
        if not hmac.compare_digest(code_hmac, candidate_hmac):
            return False, "That verification code is not correct."

        remaining_ttl = max(1, int((expires_at - now).total_seconds()))
        claimed = bool(await store.set(_vcode_used_key(code_id), "1", ex=remaining_ttl, nx=True))
        if not claimed:
            return False, "This verification code has already been used."

        await store.delete(attempts_key)
        return True, "Email verified successfully."

    return await _with_store(_verify)


async def issue_phone_otp(phone: str) -> tuple[str, datetime]:
    """Issue a 6-digit SMS OTP for a phone number, stored in Redis."""
    phone_clean = phone.strip()
    code = generate_six_digit_code()
    expires_at = _now() + timedelta(seconds=_PHONE_OTP_TTL_SECONDS)

    record = json.dumps(
        {
            "code_id": secrets.token_hex(16),
            "code_hmac": _compute_code_hmac(phone_clean, code),
            "expires_at": expires_at.isoformat(),
        }
    )

    async def _save(store: Any) -> None:
        await store.set(_pcode_key(phone_clean), record, ex=_PHONE_OTP_TTL_SECONDS)

    await _with_store(_save)
    return code, expires_at


async def verify_phone_otp(phone: str, code: str) -> tuple[bool, str]:
    """Verify a 6-digit phone OTP in Redis/store. Returns (success, message)."""
    phone_clean = phone.strip()
    code_clean = code.strip()

    async def _verify(store: Any) -> tuple[bool, str]:
        raw = await store.get(_pcode_key(phone_clean))
        if not raw:
            return False, "No OTP found for this phone number. Request a new code."

        try:
            record = json.loads(raw)
        except (TypeError, ValueError):
            return False, "No OTP found for this phone number. Request a new code."

        code_id = str(record.get("code_id", ""))
        code_hmac = str(record.get("code_hmac", ""))
        expires_at_raw = record.get("expires_at")
        if not code_id or not code_hmac or not expires_at_raw:
            return False, "No OTP found for this phone number. Request a new code."

        if await store.get(_pcode_used_key(code_id)) is not None:
            return False, "This OTP has already been used."

        expires_at = datetime.fromisoformat(str(expires_at_raw))
        now = _now()
        if now > expires_at:
            return False, "This OTP has expired. Request a new code."

        attempts_key = _pcode_attempts_key(phone_clean)
        attempts = int(await store.incr(attempts_key))
        if attempts == 1:
            await store.expire(attempts_key, _PHONE_OTP_TTL_SECONDS)
        if attempts > MAX_VERIFICATION_ATTEMPTS:
            return False, "Too many failed attempts. Please wait before trying again."

        candidate_hmac = _compute_code_hmac(phone_clean, code_clean)
        if not hmac.compare_digest(code_hmac, candidate_hmac):
            return False, "That OTP is not correct."

        remaining_ttl = max(1, int((expires_at - now).total_seconds()))
        claimed = bool(await store.set(_pcode_used_key(code_id), "1", ex=remaining_ttl, nx=True))
        if not claimed:
            return False, "This OTP has already been used."

        await store.delete(attempts_key)
        return True, "Phone verified successfully."

    return await _with_store(_verify)
