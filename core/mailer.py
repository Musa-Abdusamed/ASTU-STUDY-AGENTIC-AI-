"""Minimal SMTP sender (stdlib only). Configure SMTP_* settings to enable e-mail features."""
import logging
import smtplib
import ssl
from email.message import EmailMessage

from . import config

log = logging.getLogger("astu.mailer")
LAST_ERROR = {"message": ""}  # shown to administrators only; never contains the password


def record_error(exc: Exception) -> None:
    LAST_ERROR["message"] = f"{type(exc).__name__}: {str(exc)[:200]}"


def clear_error() -> None:
    LAST_ERROR["message"] = ""


def is_configured() -> bool:
    return bool(config.SMTP_HOST and config.SMTP_FROM)


def send(to: str, subject: str, body: str) -> None:
    if not is_configured():
        raise RuntimeError("SMTP is not configured")
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = config.SMTP_FROM, to, subject
    msg.set_content(body)
    ctx = ssl.create_default_context()
    if config.SMTP_PORT == 465:
        server = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=15, context=ctx)
    else:
        server = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15)
        server.starttls(context=ctx)
    try:
        if config.SMTP_USER:
            server.login(config.SMTP_USER, config.SMTP_PASSWORD or "")
        server.send_message(msg)
    finally:
        try:
            server.quit()
        except Exception:
            pass


def send_test(to: str) -> tuple[bool, str]:
    """Administrator diagnostic: returns (ok, human message)."""
    if not is_configured():
        return False, "E-mail is not configured."
    if "@" not in to:
        return False, "Enter a valid e-mail address."
    try:
        send(to, f"{config.APP_NAME}: test e-mail", "This is a test message. E-mail sending works.")
        clear_error()
        return True, f"Test e-mail sent to {to}. Check the inbox and the spam folder."
    except Exception as e:
        record_error(e)
        return False, f"Sending failed: {type(e).__name__}: {str(e)[:200]}"
