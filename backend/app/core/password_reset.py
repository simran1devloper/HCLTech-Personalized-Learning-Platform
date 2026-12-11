"""Forgot-password links.

The link carries a short-lived token signed with SECRET_KEY *plus the account's current password hash*. Nothing is stored: the moment the
password changes, every earlier link stops verifying, so a link works once. The separate key also means it can never be used as a sign-in."""
from __future__ import annotations

import logging
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from urllib.parse import quote

from jose import JWTError, jwt

from app.core.config import AppSettings, get_settings
from config import settings as auth_settings

log = logging.getLogger(__name__)
VALID_MINUTES = 30


def _key(password_hash: str) -> str:
    return f"{auth_settings.SECRET_KEY}|password-reset|{password_hash}"


def make_token(user_id: str, password_hash: str, minutes: int = VALID_MINUTES) -> str:
    claims = {"sub": user_id, "typ": "reset", "exp": datetime.now(timezone.utc) + timedelta(minutes=minutes)}
    return jwt.encode(claims, _key(password_hash), algorithm=auth_settings.JWT_ALGORITHM)


def subject(token: str) -> str | None:
    """The account a token claims to be for. Unverified: only used to find the key to verify it with."""
    try:
        return str(jwt.get_unverified_claims(token).get("sub") or "") or None
    except JWTError:
        return None


def is_valid(token: str, user_id: str, password_hash: str) -> bool:
    try:
        claims = jwt.decode(token, _key(password_hash), algorithms=[auth_settings.JWT_ALGORITHM])
    except JWTError:
        return False
    return claims.get("typ") == "reset" and claims.get("sub") == user_id


def reset_link(token: str, s: AppSettings | None = None) -> str:
    # built from configuration, never from the request's Host header, which an attacker controls
    return f"{(s or get_settings()).APP_URL.rstrip('/')}/reset-password?token={quote(token)}"


def send_email(to: str, link: str, s: AppSettings) -> None:
    msg = EmailMessage()
    msg["Subject"] = "Reset your LearnAI password"
    msg["From"] = f"LearnAI <{s.SMTP_USER}>"
    msg["To"] = to
    msg.set_content(f"Someone asked to reset the password for your LearnAI account.\n\n"
                    f"Choose a new password (the link works once, for {VALID_MINUTES} minutes):\n{link}\n\n"
                    "If this wasn't you, ignore this email. Your password has not changed.")
    with smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=15) as smtp:
        smtp.starttls()
        smtp.login(s.SMTP_USER, s.SMTP_PASSWORD.replace(" ", ""))   # Google shows app passwords in groups of four
        smtp.send_message(msg)


def deliver(to: str, link: str) -> None:
    """Email the link. Without SMTP settings, development prints it to the server log so the flow can still be tried."""
    s = get_settings()
    if s.SMTP_USER and s.SMTP_PASSWORD:
        try:
            send_email(to, link, s)
        except Exception as e:  # noqa: BLE001 - the caller has already answered; never log the link
            log.error("password reset email could not be sent: %s", type(e).__name__)
    elif not s.is_production:
        log.warning("SMTP is not configured. Password reset link for development: %s", link)
    else:
        log.error("password reset requested but SMTP_USER / SMTP_PASSWORD are not set")
