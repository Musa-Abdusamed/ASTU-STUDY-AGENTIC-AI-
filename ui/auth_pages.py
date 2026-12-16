"""Sign in, create account and forgot-password screens."""
import time

import streamlit as st

from core import accounts, auth, config, mailer
from ui.common import ic


def _signed_in(user: dict) -> None:
    st.session_state.user = user
    st.session_state.view = "workspace"
    st.session_state.chat_id = None
    st.rerun()


def render() -> None:
    _, col, _ = st.columns([1, 1.5, 1])
    with col:
        st.markdown(
            f"<div style='text-align:center'><div class='hero-title'>{config.APP_NAME}</div>"
            f"<div class='hero-sub' style='margin:0 auto 1rem auto'>{config.TAGLINE}<br>"
            f"<small>{config.MOTTO}</small></div></div>", unsafe_allow_html=True)
        t_in, t_up, t_reset = st.tabs([f"{ic('login')} Log in", f"{ic('person_add')} Create account",
                                       f"{ic('lock_reset')} Forgot password"])

        with t_in:
            with st.form("login"):
                email = st.text_input("Email")
                pw = st.text_input("Password", type="password")
                if st.form_submit_button("Log in", type="primary", width="stretch"):
                    user = auth.authenticate(email, pw)
                    if user:
                        _signed_in(user)
                    else:
                        st.error("Invalid email or password.")

        with t_up:
            with st.form("register"):
                name = st.text_input("Full name")
                email = st.text_input("Email", key="reg_email")
                pw = st.text_input("Password (8+ characters, letters and numbers)", type="password", key="reg_pw")
                pw2 = st.text_input("Confirm password", type="password", key="reg_pw2")
                if st.form_submit_button("Create account", type="primary", width="stretch"):
                    if pw != pw2:
                        st.error("Passwords do not match.")
                    else:
                        try:
                            accounts.validate_password(pw)
                            _signed_in(auth.register_user(name, email, pw))
                        except ValueError as e:
                            st.error(str(e))

        with t_reset:
            _reset_tab()


def _reset_to(step: str, **extra) -> None:
    st.session_state.update(reset_step=step, **extra)


def _clear_reset() -> None:
    for k in ("reset_step", "reset_target", "reset_sent_at"):
        st.session_state.pop(k, None)


def _reset_tab() -> None:
    """Forgot password: 1) enter e-mail  2) enter the OTP we e-mail  3) choose a new password."""
    ss = st.session_state
    step = ss.get("reset_step", "email")

    if step == "email":
        st.markdown("Enter the e-mail address of your account. We will send you a one-time password (OTP).")
        with st.form("reset_request"):
            email = st.text_input("Registered e-mail", key="reset_email")
            if st.form_submit_button("Send OTP to my e-mail", type="primary", width="stretch"):
                if "@" not in email:
                    st.error("Enter a valid e-mail address.")
                elif accounts.request_reset(email) == "not_configured":
                    st.error("Password reset by e-mail is not available yet. Please contact the administrator.")
                else:
                    _reset_to("code", reset_target=email.strip().lower(), reset_sent_at=time.time())
                    st.rerun()

    elif step == "code":
        target = ss.get("reset_target", "")
        st.info(f"If {accounts.mask_email(target)} is registered, a 6-digit OTP was sent to it. It expires in "
                f"{config.RESET_CODE_MINUTES} minutes. Check your spam folder if you do not see it.")
        with st.form("reset_confirm"):
            code = st.text_input("6-digit OTP", max_chars=6, key="reset_code")
            new = st.text_input("New password (8+ characters, letters and numbers)", type="password", key="reset_new")
            new2 = st.text_input("Confirm new password", type="password", key="reset_new2")
            if st.form_submit_button("Confirm OTP and change password", type="primary", width="stretch"):
                if new != new2:
                    st.error("Passwords do not match.")
                else:
                    try:
                        accounts.confirm_reset(target, code, new)
                        _reset_to("done")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
        a, b = st.columns(2)
        if a.button("Resend OTP", width="stretch", icon=ic("refresh")):
            if time.time() - ss.get("reset_sent_at", 0) < 60:
                st.warning("Please wait a minute before requesting another OTP.")
            else:
                accounts.request_reset(target)
                ss.reset_sent_at = time.time()
                st.success("A new OTP was sent.")
        b.button("Use a different e-mail", width="stretch", on_click=_clear_reset)

    else:
        st.success("Your password was changed. Open the Log in tab and sign in with your new password.")
        st.button("Start over", on_click=_clear_reset, type="tertiary")
