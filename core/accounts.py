"""Account management: profile, avatar, change password, forgot/reset password."""
import base64
import io
import logging
import secrets
from datetime import timedelta

import bcrypt
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import func, select

from . import config, mailer
from .db import PasswordReset, User, session_scope, utcnow

log = logging.getLogger("astu.accounts")
MIN_PASSWORD = 8
MAX_RESET_ATTEMPTS = 5
MAX_RESET_REQUESTS_PER_HOUR = 3
AVATAR_SIZE = 256


def _hash(secret: str) -> str:
    return bcrypt.hashpw(secret.encode(), bcrypt.gensalt()).decode()


def _check(secret: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(secret.encode(), hashed.encode())
    except ValueError:
        return False


def validate_password(pw: str) -> None:
    if len(pw) < MIN_PASSWORD:
        raise ValueError(f"Password must be at least {MIN_PASSWORD} characters.")
    if pw.strip() != pw or not any(c.isalpha() for c in pw) or not any(c.isdigit() for c in pw):
        raise ValueError("Use letters and numbers, with no leading or trailing spaces.")


# ------------------------------------------------------------------ profile
def get_user(uid: int) -> dict | None:
    with session_scope() as s:
        u = s.get(User, uid)
        return {"id": u.id, "email": u.email, "name": u.name, "role": u.role,
                "has_avatar": u.avatar is not None} if u else None


def update_name(uid: int, name: str) -> str:
    name = " ".join(name.split())
    if not (2 <= len(name) <= 120):
        raise ValueError("Name must be between 2 and 120 characters.")
    with session_scope() as s:
        s.get(User, uid).name = name
    return name


def change_password(uid: int, current: str, new: str) -> None:
    validate_password(new)
    with session_scope() as s:
        u = s.get(User, uid)
        if not u or not _check(current, u.password_hash):
            raise ValueError("Your current password is incorrect.")
        if _check(new, u.password_hash):
            raise ValueError("The new password must be different from the current one.")
        u.password_hash = _hash(new)


# ------------------------------------------------------------------ avatar
def set_avatar(uid: int, data: bytes) -> None:
    """Validate, strip metadata, crop to a square and store as a 256px JPEG."""
    if len(data) > config.MAX_AVATAR_MB * 1024 * 1024:
        raise ValueError(f"Photo is too large (max {config.MAX_AVATAR_MB} MB).")
    try:
        img = Image.open(io.BytesIO(data))
        if img.format not in ("JPEG", "PNG", "WEBP"):
            raise ValueError("Use a JPG, PNG or WEBP image.")
        if img.width * img.height > 25_000_000:
            raise ValueError("Image dimensions are too large.")
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", img.size, (255, 255, 255))
            img = img.convert("RGBA")
            bg.paste(img, mask=img.split()[-1])
            img = bg
        else:
            img = img.convert("RGB")
        img = ImageOps.fit(img, (AVATAR_SIZE, AVATAR_SIZE), method=Image.Resampling.LANCZOS)
    except (UnidentifiedImageError, OSError):
        raise ValueError("That file is not a valid image.")
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=85)  # re-encoding drops EXIF and embedded payloads
    with session_scope() as s:
        s.get(User, uid).avatar = out.getvalue()


def remove_avatar(uid: int) -> None:
    with session_scope() as s:
        s.get(User, uid).avatar = None


def get_avatar(uid: int) -> bytes | None:
    with session_scope() as s:
        u = s.get(User, uid)
        return bytes(u.avatar) if u and u.avatar else None


def avatar_data_uri(uid: int) -> str | None:
    data = get_avatar(uid)
    return "data:image/jpeg;base64," + base64.b64encode(data).decode() if data else None


# ------------------------------------------------------------------ forgot / reset password
def _issue_code(s, user: User, minutes: int) -> str:
    for old in s.scalars(select(PasswordReset).where(PasswordReset.user_id == user.id,
                                                     PasswordReset.used.is_(False))):
        old.used = True  # only one live code per user
    code = f"{secrets.randbelow(10**6):06d}"
    s.add(PasswordReset(user_id=user.id, code_hash=_hash(code), expires_at=utcnow() + timedelta(minutes=minutes)))
    return code


def mask_email(email: str) -> str:
    """'abebe.k@astu.edu.et' -> 'ab***@astu.edu.et' (shown on screen without revealing the whole address)."""
    local, _, domain = email.partition("@")
    return f"{local[:2]}***@{domain}" if domain else email


def request_reset(email: str) -> str:
    """Send a 6-digit one-time password by e-mail. Returns 'sent' or 'not_configured'.
    The result never reveals whether the e-mail is registered."""
    if not mailer.is_configured():
        return "not_configured"
    email = email.strip().lower()
    with session_scope() as s:
        user = s.scalar(select(User).where(User.email == email))
        if not user:
            return "sent"
        recent = s.scalar(select(func.count(PasswordReset.id)).where(
            PasswordReset.user_id == user.id, PasswordReset.created_at > utcnow() - timedelta(hours=1)))
        if (recent or 0) >= MAX_RESET_REQUESTS_PER_HOUR:
            return "sent"  # silently rate-limited
        code = _issue_code(s, user, config.RESET_CODE_MINUTES)
        name, to = user.name, user.email
    try:
        mailer.send(to, f"{config.APP_NAME}: your one-time password (OTP)",
                    f"Hello {name},\n\nYour one-time password (OTP) for resetting your password is: {code}\n\n"
                    f"It expires in {config.RESET_CODE_MINUTES} minutes and can be used once. "
                    "If you did not request this, you can ignore this message; your password has not changed.\n\n"
                    f"{config.APP_NAME}\n")
        mailer.clear_error()
    except Exception as e:
        mailer.record_error(e)  # visible to administrators under Admin > Email
        log.exception("Could not send reset e-mail")  # logged without the code
    return "sent"


def confirm_reset(email: str, code: str, new_password: str) -> None:
    generic = ValueError("Invalid or expired code.")
    validate_password(new_password)
    with session_scope() as s:
        user = s.scalar(select(User).where(User.email == email.strip().lower()))
        if not user:
            raise generic
        row = s.scalar(select(PasswordReset).where(
            PasswordReset.user_id == user.id, PasswordReset.used.is_(False))
            .order_by(PasswordReset.id.desc()))
        if not row or row.expires_at < utcnow() or row.attempts >= MAX_RESET_ATTEMPTS:
            raise generic
        row.attempts += 1
        if not _check(code.strip(), row.code_hash):
            s.commit()  # keep the attempt counter
            raise generic
        row.used = True
        user.password_hash = _hash(new_password)
