"""Shared UI helpers: icons, design system CSS, avatars. No emoji anywhere: Material icons only."""
import html

import streamlit as st

from core import accounts, config
from core.paging import page_slice

ICON_USER, ICON_BOT = ":material/person:", ":material/smart_toy:"


def ic(name: str) -> str:
    """Material icon token usable inside labels and markdown."""
    return f":material/{name}:"


# Design tokens: navy primary, soft blue secondary, subtle purple accent. Colours that depend on light/dark mode are
# defined in .streamlit/config.toml ([theme.light] / [theme.dark]); this CSS only uses theme-neutral tints.
CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
.stApp { font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif; }
/* Streamlit's fixed top bar is ~3.75rem tall: keep content below it so labels are never covered */
.block-container { padding-top: 4.5rem; max-width: 1500px; }
h1, h2, h3 { letter-spacing: -0.01em; font-weight: 650; }

/* buttons, inputs: consistent radius + subtle transitions + visible keyboard focus */
.stButton > button, .stDownloadButton > button, [data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div {
    border-radius: 10px; transition: background-color .15s ease, border-color .15s ease, box-shadow .15s ease; }
button:focus-visible, input:focus-visible, textarea:focus-visible, [role="radio"]:focus-visible {
    outline: 2px solid #7C5CFA; outline-offset: 2px; }

/* sidebar navigation: left aligned, compact */
[data-testid="stSidebar"] .stButton > button { justify-content: flex-start; text-align: left; padding: .35rem .7rem; }
[data-testid="stSidebar"] .stButton > button p { font-weight: 500; }
.sb-brand { font-weight: 700; font-size: 1.05rem; letter-spacing: -0.01em; margin: 0 0 .1rem 0; }
.sb-tag { font-size: .72rem; opacity: .65; margin-bottom: .6rem; }
.sb-section { font-size: .68rem; text-transform: uppercase; letter-spacing: .08em; opacity: .55; margin: .9rem 0 .25rem .2rem; }

/* chat: user messages on the right, assistant on the left */
[data-testid="stChatMessage"] { border-radius: 14px; padding: .8rem 1rem; margin-bottom: .5rem; }
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    flex-direction: row-reverse; margin-left: 12%; background: rgba(61, 90, 180, .10); }
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) { margin-right: 4%; }

/* cards + chips */
.chip { display: inline-block; font-size: .72rem; font-weight: 600; padding: .12rem .55rem; border-radius: 999px;
    background: rgba(124, 92, 250, .14); color: inherit; border: 1px solid rgba(124, 92, 250, .35); }
.chip-ok { background: rgba(34, 160, 90, .14); border-color: rgba(34, 160, 90, .4); }
.chip-warn { background: rgba(230, 160, 20, .16); border-color: rgba(230, 160, 20, .45); }
.avatar { border-radius: 50%; object-fit: cover; display: inline-block; }
.avatar-fallback { border-radius: 50%; display: inline-flex; align-items: center; justify-content: center;
    background: #1F3A93; color: #fff; font-weight: 600; }
.profile-row { display: flex; align-items: center; gap: .6rem; }
.profile-name { font-weight: 600; font-size: .9rem; line-height: 1.15; }
.profile-role { font-size: .72rem; opacity: .65; }
.hero-title { font-size: 2.1rem; font-weight: 700; letter-spacing: -0.02em; margin: .6rem 0 .2rem 0; }
.hero-sub { opacity: .75; margin-bottom: 1.2rem; max-width: 46rem; }

/* feature cards: identical structure and fixed min-heights so every card is the same height */
.card-title { font-weight: 650; font-size: 1.02rem; min-height: 2.6em; line-height: 1.3; }
.card-desc { font-size: .84rem; opacity: .72; min-height: 4.6em; line-height: 1.35; }

@media (max-width: 768px) {
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) { margin-left: 0; }
  .hero-title { font-size: 1.6rem; }
}
"""


def inject_css() -> None:
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


@st.cache_data(ttl=600, show_spinner=False)
def _avatar_uri(uid: int, version: int) -> str | None:
    return accounts.avatar_data_uri(uid)


def refresh_avatar() -> None:
    st.session_state["avatar_version"] = st.session_state.get("avatar_version", 0) + 1


def avatar_html(uid: int, name: str, size: int = 38) -> str:
    uri = _avatar_uri(uid, st.session_state.get("avatar_version", 0))
    if uri:  # the data URI comes from our own re-encoded JPEG, never from user-supplied markup
        return f'<img class="avatar" src="{uri}" width="{size}" height="{size}" alt="Profile photo">'
    initials = "".join(p[0] for p in name.split()[:2]).upper() or "U"
    return (f'<span class="avatar-fallback" style="width:{size}px;height:{size}px;font-size:{size // 2.6:.0f}px">'
            f"{html.escape(initials)}</span>")


def profile_block(user: dict, size: int = 38) -> None:
    role = "Administrator" if user["role"] == "admin" else "Student"
    st.markdown(f'<div class="profile-row">{avatar_html(user["id"], user["name"], size)}'
                f'<div><div class="profile-name">{html.escape(user["name"])}</div>'
                f'<div class="profile-role">{role}</div></div></div>', unsafe_allow_html=True)


def page_header(title: str, subtitle: str = "") -> None:
    st.title(title)
    if subtitle:
        st.caption(subtitle)


def empty_state(icon: str, title: str, text: str) -> None:
    with st.container(border=True):
        st.markdown(f"#### {ic(icon)} {title}")
        st.caption(text)


def human_date(dt) -> str:
    return dt.strftime("%d %b %Y") if dt else ""


def _set(key: str, value: int) -> None:
    st.session_state[key] = value


def paginate(items: list, size: int, key: str) -> list:
    """Show Previous/Next controls and return the current slice of items."""
    start, end, pages = page_slice(len(items), st.session_state.get(key, 0), size)
    page = start // size
    if pages > 1:
        a, b, c = st.columns([1.2, 3, 1.2], vertical_alignment="center")
        a.button("Previous", icon=ic("chevron_left"), key=f"{key}_prev", disabled=page == 0,
                 on_click=_set, args=(key, page - 1))
        b.caption(f"Page {page + 1} of {pages}  ·  {len(items)} items")
        c.button("Next", icon=ic("chevron_right"), key=f"{key}_next", disabled=page >= pages - 1,
                 on_click=_set, args=(key, page + 1))
    return items[start:end]
