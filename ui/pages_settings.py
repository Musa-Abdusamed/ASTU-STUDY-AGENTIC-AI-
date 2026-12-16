"""Settings: profile photo, name, password, assistant memory, appearance. Same page for students and admins."""
import streamlit as st

from core import accounts, config, study
from ui.common import avatar_html, ic, page_header, refresh_avatar


def render(user: dict) -> None:
    page_header("Settings", "Manage your profile, password and what the assistant remembers.")
    t_profile, t_security, t_memory, t_look = st.tabs([
        f"{ic('person')} Profile", f"{ic('lock')} Password", f"{ic('psychology')} Assistant memory",
        f"{ic('palette')} Appearance"])

    with t_profile:
        left, right = st.columns([1, 3], vertical_alignment="center")
        left.markdown(avatar_html(user["id"], user["name"], 96), unsafe_allow_html=True)
        right.markdown(f"**{user['name']}**  \n{user['email']}  \n{'Administrator' if user['role'] == 'admin' else 'Student'}")

        st.markdown("##### Profile photo")
        photo = st.file_uploader("Upload a JPG, PNG or WEBP image (max "
                                 f"{config.MAX_AVATAR_MB} MB)", type=["jpg", "jpeg", "png", "webp"], key="avatar_up")
        c1, c2 = st.columns(2)
        if c1.button("Save photo", icon=ic("upload"), type="primary", disabled=photo is None, width="stretch"):
            try:
                accounts.set_avatar(user["id"], photo.getvalue())
                refresh_avatar()
                st.rerun()
            except ValueError as e:
                st.error(str(e))
        if c2.button("Remove photo", icon=ic("delete"), width="stretch"):
            accounts.remove_avatar(user["id"])
            refresh_avatar()
            st.rerun()

        st.markdown("##### Name")
        with st.form("name_form"):
            name = st.text_input("Display name", value=user["name"])
            if st.form_submit_button("Save name"):
                try:
                    st.session_state.user["name"] = accounts.update_name(user["id"], name)
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))

    with t_security:
        with st.form("pw_form", clear_on_submit=True):
            cur = st.text_input("Current password", type="password")
            new = st.text_input("New password (8+ characters, letters and numbers)", type="password")
            new2 = st.text_input("Confirm new password", type="password")
            if st.form_submit_button("Change password", type="primary"):
                if new != new2:
                    st.error("The new passwords do not match.")
                else:
                    try:
                        accounts.change_password(user["id"], cur, new)
                        st.success("Password changed.")
                    except ValueError as e:
                        st.error(str(e))
        st.caption("Forgot your password? Log out and use the Forgot password tab on the sign-in screen.")

    with t_memory:
        st.caption("Facts the assistant remembers to personalize help. Tell it to remember something in chat, "
                   "or delete items here.")
        mem = study.list_memories(user["id"])
        if not mem:
            st.info("Nothing remembered yet.")
        for m in mem:
            c1, c2 = st.columns([8, 1], vertical_alignment="center")
            c1.write(m["fact"])
            if c2.button("", icon=ic("delete"), key=f"dm_{m['id']}", type="tertiary", help="Forget this"):
                study.delete_memory(user["id"], m["id"])
                st.rerun()

    with t_look:
        st.markdown("**Theme**")
        st.write("Light and dark themes are both configured. Switch with the menu in the top-right corner of the page: "
                 "three dots, then Settings, then Choose app theme (Light, Dark, or Use system setting).")
        st.caption("Streamlit applies the choice to the whole app instantly and remembers it in your browser.")
