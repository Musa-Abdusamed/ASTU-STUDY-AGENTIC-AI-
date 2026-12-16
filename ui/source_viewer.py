"""Dialog that opens the cited page of the original PDF."""
import streamlit as st

from core import pdfview
from ui.common import ic


def open_source(doc_id: int, page: int) -> None:
    st.session_state.view_source = (doc_id, int(page))
    st.session_state.src_page = int(page)


def _step(delta: int) -> None:
    st.session_state.src_page = max(1, st.session_state.get("src_page", 1) + delta)


@st.dialog("Source page", width="large")
def _dialog(user: dict, doc_id: int, page: int) -> None:
    page = st.session_state.get("src_page", page)
    try:
        png = pdfview.render_page(user, doc_id, page)
    except PermissionError:
        st.error("You do not have access to this document.")
        return
    except ValueError:
        st.warning("That page does not exist.")
        st.button("Back one page", on_click=_step, args=(-1,))
        return
    if png is None:
        st.info("The original PDF was not stored for this document, so only the cited passage is available. "
                "An administrator can attach the original in Admin > Documents.")
        return
    a, b, c = st.columns([1, 3, 1], vertical_alignment="center")
    a.button("Previous", icon=ic("chevron_left"), on_click=_step, args=(-1,), disabled=page <= 1)
    b.caption(f"Page {page}")
    c.button("Next", icon=ic("chevron_right"), on_click=_step, args=(1,))
    st.image(png, width="stretch")
    got = pdfview.original(user, doc_id)
    if got:
        st.download_button("Download the full PDF", got[1], file_name=got[0], mime="application/pdf", icon=ic("download"))


def render_if_requested(user: dict) -> None:
    req = st.session_state.pop("view_source", None)
    if req:
        _dialog(user, *req)
