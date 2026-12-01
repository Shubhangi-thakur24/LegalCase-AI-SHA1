"""Outbound SMS delivery helpers for phone OTP flows."""

from __future__ import annotations

import logging

from backend.core.config import get_settings

logger = logging.getLogger(__name__)


def _is_dev_preview() -> bool:
    settings = get_settings()
    return str(getattr(settings, "environment", "development")).strip().lower() != "production"


async def send_sms_otp(phone: str, code: str) -> dict:
    """Send a 6-digit OTP to a phone number.

    No SMS provider is configured, so in non-production this returns a
    ``preview`` result with the code embedded for local testing. In production
    it raises unless an SMS provider is wired in here.
    """
    settings = get_settings()
    if not _is_dev_preview():
        raise RuntimeError("SMS provider is not configured")

    logger.info("[DEV SMS preview] to %s: code=%s", phone, code)
    return {
        "channel": "preview",
        "code": code,
        "expires_in_seconds": 24 * 3600,
    }
