import io

import pytest
from PIL import Image

from core import accounts, auth, config, db, mailer


def _png(size=(600, 400), color=(10, 120, 200), mode="RGB"):
    buf = io.BytesIO()
    Image.new(mode, size, color).save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------- change password
def test_change_password(mkuser):
    u = mkuser()
    accounts.change_password(u["id"], "password123", "NewPass456")
    assert auth.authenticate(u["email"], "NewPass456")
    assert auth.authenticate(u["email"], "password123") is None


@pytest.mark.parametrize("current,new,msg", [
    ("wrong-pass1", "NewPass456", "current password is incorrect"),
    ("password123", "password123", "different"),
    ("password123", "short1", "at least 8"),
    ("password123", "onlyletters", "letters and numbers"),
])
def test_change_password_rejections(mkuser, current, new, msg):
    u = mkuser()
    with pytest.raises(ValueError, match=msg):
        accounts.change_password(u["id"], current, new)


# ---------------------------------------------------------------- profile + avatar (user and admin)
@pytest.mark.parametrize("role", ["user", "admin"])
def test_avatar_roundtrip_for_user_and_admin(mkuser, role):
    u = mkuser(role)
    assert accounts.get_avatar(u["id"]) is None
    accounts.set_avatar(u["id"], _png())
    data = accounts.get_avatar(u["id"])
    img = Image.open(io.BytesIO(data))
    assert img.format == "JPEG" and img.size == (256, 256)          # normalized
    assert accounts.avatar_data_uri(u["id"]).startswith("data:image/jpeg;base64,")
    accounts.remove_avatar(u["id"])
    assert accounts.get_avatar(u["id"]) is None


def test_avatar_transparent_png_and_exif_stripped(mkuser):
    u = mkuser()
    accounts.set_avatar(u["id"], _png(mode="RGBA", color=(0, 0, 0, 0)))
    img = Image.open(io.BytesIO(accounts.get_avatar(u["id"])))
    assert img.getpixel((5, 5))[0] > 240                             # transparent -> white background
    assert not img.getexif()


@pytest.mark.parametrize("payload,msg", [
    (b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", "not a valid image"),
    (b"MZ\x90\x00 this is an executable", "not a valid image"),
    (b"x" * (3 * 1024 * 1024), "too large"),
])
def test_avatar_rejects_bad_files(mkuser, payload, msg):
    u = mkuser()
    with pytest.raises(ValueError, match=msg):
        accounts.set_avatar(u["id"], payload)
    assert accounts.get_avatar(u["id"]) is None


def test_avatar_is_private_per_user(mkuser):
    a, b = mkuser(), mkuser()
    accounts.set_avatar(a["id"], _png())
    assert accounts.get_avatar(b["id"]) is None


def test_update_name(mkuser):
    u = mkuser()
    assert accounts.update_name(u["id"], "  Abebe   Kebede ") == "Abebe Kebede"
    with pytest.raises(ValueError):
        accounts.update_name(u["id"], "x")


# ---------------------------------------------------------------- forgot / reset password
@pytest.fixture
def smtp(monkeypatch):
    sent = []
    monkeypatch.setattr(config, "SMTP_HOST", "smtp.test")
    monkeypatch.setattr(config, "SMTP_FROM", "noreply@astu.edu.et")
    monkeypatch.setattr(mailer, "send", lambda to, subject, body: sent.append((to, subject, body)))
    return sent


def _code(sent):
    import re
    return re.search(r"is: (\d{6})", sent[-1][2]).group(1)


def test_reset_flow_end_to_end(mkuser, smtp):
    u = mkuser()
    assert accounts.request_reset(u["email"]) == "sent"
    assert smtp and smtp[-1][0] == u["email"]
    accounts.confirm_reset(u["email"], _code(smtp), "BrandNew789")
    assert auth.authenticate(u["email"], "BrandNew789")
    with pytest.raises(ValueError, match="Invalid or expired"):      # code is single-use
        accounts.confirm_reset(u["email"], _code(smtp), "Another789x")


def test_reset_for_admin(mkuser, smtp):
    admin = mkuser("admin")
    accounts.request_reset(admin["email"])
    accounts.confirm_reset(admin["email"], _code(smtp), "AdminNew789")
    assert auth.authenticate(admin["email"], "AdminNew789")["role"] == "admin"


def test_reset_unknown_email_is_indistinguishable(smtp):
    assert accounts.request_reset("nobody@astu.edu.et") == "sent"
    assert smtp == []                                                 # nothing sent, same answer


def test_reset_not_configured_is_reported(mkuser, monkeypatch):
    monkeypatch.setattr(config, "SMTP_HOST", "")
    assert accounts.request_reset(mkuser()["email"]) == "not_configured"


def test_wrong_code_attempts_lock_out(mkuser, smtp):
    u = mkuser()
    accounts.request_reset(u["email"])
    good = _code(smtp)
    for _ in range(accounts.MAX_RESET_ATTEMPTS):
        with pytest.raises(ValueError):
            accounts.confirm_reset(u["email"], "000000" if good != "000000" else "111111", "NewPass456")
    with pytest.raises(ValueError):                                   # even the right code is now refused
        accounts.confirm_reset(u["email"], good, "NewPass456")


def test_expired_code_rejected(mkuser, smtp):
    u = mkuser()
    accounts.request_reset(u["email"])
    from datetime import timedelta
    with db.session_scope() as s:
        for r in s.query(db.PasswordReset):
            r.expires_at = db.utcnow() - timedelta(minutes=1)
    with pytest.raises(ValueError, match="Invalid or expired"):
        accounts.confirm_reset(u["email"], _code(smtp), "NewPass456")


def test_new_request_invalidates_old_code(mkuser, smtp):
    u = mkuser()
    accounts.request_reset(u["email"]); first = _code(smtp)
    accounts.request_reset(u["email"]); second = _code(smtp)
    with pytest.raises(ValueError):
        accounts.confirm_reset(u["email"], first, "NewPass456")
    accounts.confirm_reset(u["email"], second, "NewPass456")


def test_request_rate_limit(mkuser, smtp):
    u = mkuser()
    for _ in range(6):
        accounts.request_reset(u["email"])
    assert len(smtp) == accounts.MAX_RESET_REQUESTS_PER_HOUR


def test_mask_email():
    assert accounts.mask_email("abebe.k@astu.edu.et") == "ab***@astu.edu.et" and accounts.mask_email("nodomain") == "nodomain"


def test_mail_failure_is_visible_to_admins_but_not_to_the_requester(mkuser, monkeypatch):
    from core import mailer
    monkeypatch.setattr(config, "SMTP_HOST", "smtp.test")
    monkeypatch.setattr(config, "SMTP_FROM", "noreply@astu.edu.et")

    def boom(to, subject, body):
        raise RuntimeError("535 authentication failed")
    monkeypatch.setattr(mailer, "send", boom)
    u = mkuser()
    assert accounts.request_reset(u["email"]) == "sent"             # same answer: nothing leaks to the requester
    assert "authentication failed" in mailer.LAST_ERROR["message"]    # but the administrator can see why
    mailer.clear_error()


def test_send_test_email_reports_success_and_failure(monkeypatch):
    from core import mailer
    sent = []
    monkeypatch.setattr(config, "SMTP_HOST", "smtp.test"); monkeypatch.setattr(config, "SMTP_FROM", "a@b.et")
    monkeypatch.setattr(mailer, "send", lambda to, s, b: sent.append(to))
    assert mailer.send_test("me@astu.edu.et")[0] is True and sent == ["me@astu.edu.et"]
    assert mailer.send_test("not-an-email")[0] is False
    monkeypatch.setattr(mailer, "send", lambda *a: (_ for _ in ()).throw(RuntimeError("timeout")))
    ok, msg = mailer.send_test("me@astu.edu.et")
    assert ok is False and "timeout" in msg
    monkeypatch.setattr(config, "SMTP_HOST", "")
    assert mailer.send_test("me@astu.edu.et") == (False, "E-mail is not configured.")
    mailer.clear_error()


def test_otp_email_text_mentions_expiry_and_is_single_use(mkuser, smtp):
    u = mkuser()
    accounts.request_reset(u["email"])
    body = smtp[-1][2]
    assert "one-time password (OTP)" in body and f"{config.RESET_CODE_MINUTES} minutes" in body
    assert config.RESET_CODE_MINUTES == 10


def test_reset_code_is_not_stored_in_plaintext(mkuser, smtp):
    u = mkuser()
    accounts.request_reset(u["email"])
    with db.session_scope() as s:
        row = s.query(db.PasswordReset).one()
        assert _code(smtp) not in row.code_hash and row.code_hash.startswith("$2")
