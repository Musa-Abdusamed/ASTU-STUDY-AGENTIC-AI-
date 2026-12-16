"""Left navigation: branding, new chat, sections, recent conversations, profile and logout."""
import streamlit as st

from core import chats, config
from ui.common import ic, profile_block

NAV = [
    ("workspace", "Workspace", "chat_bubble"),
    ("tutor", "AI Tutor", "psychology"),
    ("research", "Research Assistant", "travel_explore"),
    ("courses", "My Courses", "school"),
    ("documents", "My Documents", "description"),
    ("quizzes", "Quizzes and Exams", "quiz"),
    ("flashcards", "Flashcards", "style"),
    ("summarizer", "Chapter Summarizer", "summarize"),
    ("planner", "Study Planner", "event_note"),
    ("progress", "Learning Progress", "monitoring"),
    ("settings", "Settings", "settings"),
]
ADMIN_NAV = ("admin", "Admin", "admin_panel_settings")


def _go(view: str) -> None:
    st.session_state.view = view


def _new_chat(mode: str = "auto", preset: str | None = None) -> None:
    st.session_state.update(view="workspace", chat_id=None, mode=mode, preset=preset, regen=False, inspect_idx=None)


def _open_chat(chat: dict) -> None:
    st.session_state.update(view="workspace", chat_id=chat["id"], mode=chat["mode"], course_sel=chat["course_id"],
                            preset=None, regen=False, inspect_idx=None)


def _delete_chat(user_id: int, chat_id: int) -> None:
    chats.delete_chat(user_id, chat_id)
    if st.session_state.get("chat_id") == chat_id:
        st.session_state.chat_id = None


def _logout() -> None:
    for k in list(st.session_state.keys()):
        del st.session_state[k]


def _nav_target(view: str) -> None:
    if view == "tutor":
        _new_chat("auto", "tutor")
    elif view == "research":
        _new_chat("web", "research")
    else:
        _go(view)


def render(user: dict) -> None:
    view = st.session_state.get("view", "workspace")
    preset = st.session_state.get("preset")
    current = view if view != "workspace" else (preset if preset in ("tutor", "research") else "workspace")

    with st.sidebar:
        st.markdown(f"<div class='sb-brand'>{config.APP_NAME}</div><div class='sb-tag'>{config.TAGLINE}</div>",
                    unsafe_allow_html=True)
        st.button("New chat", icon=ic("add"), type="primary", width="stretch", key="nav_new",
                  on_click=_new_chat)

        st.markdown("<div class='sb-section'>Navigate</div>", unsafe_allow_html=True)
        for key, label, icon in NAV + ([ADMIN_NAV] if user["role"] == "admin" else []):
            st.button(label, icon=ic(icon), key=f"nav_{key}", width="stretch",
                      type="secondary" if current == key else "tertiary",
                      on_click=_nav_target, args=(key,))

        st.markdown("<div class='sb-section'>Recent conversations</div>", unsafe_allow_html=True)
        recent = chats.list_chats(user["id"], 15)
        if not recent:
            st.caption("No conversations yet.")
        for c in recent:
            c1, c2 = st.columns([6, 1], vertical_alignment="center")
            c1.button(c["title"][:34], key=f"chat_{c['id']}", width="stretch", on_click=_open_chat, args=(c,),
                      type="secondary" if c["id"] == st.session_state.get("chat_id") else "tertiary")
            c2.button("", icon=ic("delete"), key=f"del_{c['id']}", help="Delete conversation", type="tertiary",
                      on_click=_delete_chat, args=(user["id"], c["id"]))

        st.divider()
        profile_block(user)
        st.button("Log out", icon=ic("logout"), width="stretch", key="nav_logout", on_click=_logout)
