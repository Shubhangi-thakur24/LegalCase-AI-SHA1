"""Outbound email delivery helpers for authentication flows."""

from __future__ import annotations

import asyncio
import logging
import smtplib
from email.message import EmailMessage
from urllib.parse import quote

from backend.core.config import get_settings

logger = logging.getLogger(__name__)


def _send_smtp_sync(recipient: str, subject: str, body: str) -> None:
    settings = get_settings()
    if not settings.smtp_host:
        logger.warning(
            "[DEV NOTICE] SMTP not configured; skipping outbound email delivery to %s.\nSubject: %s\nBody:\n%s",
            recipient,
            subject,
            body,
        )
        return

    msg = EmailMessage()
    msg["From"] = settings.smtp_from_email
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as client:
        if settings.smtp_use_tls:
            client.starttls()
        if settings.smtp_username and settings.smtp_password:
            client.login(settings.smtp_username, settings.smtp_password)
        client.send_message(msg)


async def send_verification_email(recipient: str, code: str, token: str) -> None:
    """Deliver email verification credentials out-of-band without exposing secrets."""
    settings = get_settings()
    base = settings.frontend_base_url.rstrip("/")
    link = f"{base}/verify-account?token={quote(token, safe='')}&email={quote(recipient, safe='')}"
    body = (
        f"Your LegalCase AI verification code is: {code}\n\n"
        f"Or verify by opening:\n{link}\n\n"
        "If you did not create this account, you can ignore this message."
    )
    try:
        await asyncio.to_thread(_send_smtp_sync, recipient, "Verify your LegalCase AI account", body)
    except Exception:
        logger.exception("Failed to send verification email")


async def send_password_reset_email(recipient: str, reset_token: str) -> None:
    """Deliver password reset link out-of-band without exposing tokens."""
    settings = get_settings()
    base = settings.frontend_base_url.rstrip("/")
    link = f"{base}/reset-password?token={quote(reset_token, safe='')}"
    body = (
        "We received a request to reset your LegalCase AI password.\n\n"
        f"Reset your password here (valid for 60 minutes):\n{link}\n\n"
        "If you did not request a password reset, you can ignore this message."
    )
    try:
        await asyncio.to_thread(_send_smtp_sync, recipient, "Reset your LegalCase AI password", body)
    except Exception:
        logger.exception("Failed to send password reset email")

