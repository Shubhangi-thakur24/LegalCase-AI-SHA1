"""Outbound email delivery helpers for authentication flows."""

from __future__ import annotations

import asyncio
import logging
import smtplib
from email.message import EmailMessage
from urllib.parse import quote

from backend.core.config import get_settings

logger = logging.getLogger(__name__)


def _send_smtp_sync(recipient: str, subject: str, text_body: str, html_body: str | None = None) -> None:
    settings = get_settings()
    if not settings.smtp_host or not settings.smtp_username or not settings.smtp_password:
        logger.warning(
            "[DEV NOTICE] SMTP credentials not fully configured; skipping outbound email to %s.\nSubject: %s\nBody:\n%s",
            recipient, subject, text_body,
        )
        return

    msg = EmailMessage()
    msg["From"] = settings.smtp_from_email or f"LegalCase AI <{settings.smtp_username}>"
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    port = int(settings.smtp_port or 587)
    logger.info("Sending email to %s via %s:%d ...", recipient, settings.smtp_host, port)

    if port == 465:
        with smtplib.SMTP_SSL(settings.smtp_host, port, timeout=15) as client:
            client.login(settings.smtp_username, settings.smtp_password)
            client.send_message(msg)
    else:
        with smtplib.SMTP(settings.smtp_host, port, timeout=15) as client:
            if settings.smtp_use_tls:
                client.starttls()
            client.login(settings.smtp_username, settings.smtp_password)
            client.send_message(msg)

    logger.info("Email delivered to %s", recipient)


async def send_verification_email(recipient: str, code: str, token: str) -> None:
    """Deliver email verification credentials out-of-band."""
    settings = get_settings()
    base = settings.frontend_base_url.rstrip("/")
    link = f"{base}/verify-account?token={quote(token, safe='')}&email={quote(recipient, safe='')}"
    text_body = (
        f"Your LegalCase AI verification code is: {code}\n\n"
        f"Or verify by clicking:\n{link}\n\n"
        "This code expires in 24 hours.\n"
        "If you did not create this account, ignore this email."
    )
    html_body = f"""
<div style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;max-width:520px;margin:0 auto;padding:28px 24px;border:1px solid #e2e8f0;border-radius:8px;background:#fff">
  <h2 style="color:#1e293b;margin-top:0;font-size:20px;font-weight:700">LegalCase AI — Verify your email</h2>
  <p style="color:#475569;font-size:14px;line-height:1.6">Use the code below to verify your email address. It expires in <strong>24 hours</strong>.</p>
  <div style="background:#f8fafc;border:1px solid #e2e8f0;padding:20px;border-radius:6px;text-align:center;margin:20px 0">
    <span style="font-family:monospace;font-size:34px;font-weight:700;letter-spacing:8px;color:#0f172a">{code}</span>
  </div>
  <div style="text-align:center;margin:20px 0">
    <a href="{link}" style="display:inline-block;background:#0f172a;color:#fff;padding:11px 24px;border-radius:6px;text-decoration:none;font-weight:600;font-size:14px">Verify Account</a>
  </div>
  <p style="color:#94a3b8;font-size:11px;margin-top:28px;border-top:1px solid #e2e8f0;padding-top:14px">If you did not create an account, please ignore this email.</p>
</div>"""
    try:
        await asyncio.to_thread(_send_smtp_sync, recipient, f"{code} is your LegalCase AI verification code", text_body, html_body)
    except Exception:
        logger.exception("Failed to send verification email to %s", recipient)


async def send_password_reset_email(recipient: str, reset_token: str) -> None:
    """Deliver password reset link out-of-band."""
    settings = get_settings()
    base = settings.frontend_base_url.rstrip("/")
    link = f"{base}/reset-password?token={quote(reset_token, safe='')}"
    text_body = (
        "We received a request to reset your LegalCase AI password.\n\n"
        f"Reset your password (valid 60 minutes):\n{link}\n\n"
        "If you did not request this, ignore this email."
    )
    html_body = f"""
<div style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;max-width:520px;margin:0 auto;padding:28px 24px;border:1px solid #e2e8f0;border-radius:8px;background:#fff">
  <h2 style="color:#1e293b;margin-top:0;font-size:20px;font-weight:700">LegalCase AI — Reset your password</h2>
  <p style="color:#475569;font-size:14px;line-height:1.6">We received a request to reset your password. Click the button below — this link expires in <strong>60 minutes</strong>.</p>
  <div style="text-align:center;margin:24px 0">
    <a href="{link}" style="display:inline-block;background:#0f172a;color:#fff;padding:12px 28px;border-radius:6px;text-decoration:none;font-weight:600;font-size:14px">Reset Password</a>
  </div>
  <p style="color:#94a3b8;font-size:11px;margin-top:28px;border-top:1px solid #e2e8f0;padding-top:14px">If you did not request a password reset, ignore this email. Your password will not change.</p>
</div>"""
    try:
        await asyncio.to_thread(_send_smtp_sync, recipient, "Reset your LegalCase AI password", text_body, html_body)
    except Exception:
        logger.exception("Failed to send password reset email to %s", recipient)
