"""Email adapter (SMTP in production, console log fallback in development)."""

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


def _send_smtp(to_email: str, subject: str, body: str) -> bool:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = to_email
    msg.set_content(body)
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
        server.starttls()
        if settings.SMTP_USER and settings.SMTP_PASSWORD:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(msg)
    return True


def send_verification_email(to_email: str, token: str) -> None:
    link = f"{settings.FRONTEND_URL}/verify-email?token={token}"
    if not settings.SMTP_HOST:
        logger.info("[DEV EMAIL SIMULATED] Email verification requested for %s -> %s", to_email, link)
        return
    try:
        _send_smtp(
            to_email,
            "Verify your email — AI Fake News Detection System",
            f"Please verify your email address by visiting:\n\n{link}\n\nThis link expires in {settings.EMAIL_VERIFY_EXPIRE_HOURS} hours.",
        )
    except Exception as exc:
        logger.error("Failed to send verification email to %s: %s", to_email, exc)


def send_password_reset_email(to_email: str, token: str) -> None:
    link = f"{settings.FRONTEND_URL}/reset-password?token={token}"
    if not settings.SMTP_HOST:
        logger.info("[DEV EMAIL SIMULATED] Password reset requested for %s -> %s", to_email, link)
        return
    try:
        _send_smtp(
            to_email,
            "Reset your password — AI Fake News Detection System",
            f"A password reset was requested for your account. Use this single-use link within {settings.PASSWORD_RESET_EXPIRE_MINUTES} minutes:\n\n{link}\n\nIf you did not request this, ignore this email.",
        )
    except Exception as exc:
        logger.error("Failed to send password reset email to %s: %s", to_email, exc)
