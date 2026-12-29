"""Email notification helper with SMTP support and safe local fallback logging."""

from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage

logger = logging.getLogger("prakalp.email")


def send_email_notification(to_email: str, subject: str, body: str) -> bool:
    """Send an email via SMTP when configured; otherwise log cleanly without failing requests."""
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587") or "587")
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_user or "noreply@prakalp.edu").strip()

    if not smtp_host:
        logger.info("[email-fallback] To=%s | Subject=%s | Body omitted (SMTP not configured)", to_email, subject)
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = smtp_from
    msg["To"] = to_email
    msg.set_content(body)

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            server.starttls()
            if smtp_user and smtp_pass:
                server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        return True
    except Exception as exc:  # pragma: no cover - external network failure
        logger.warning("[email-error] Failed sending to %s: %s", to_email, exc)
        return False
