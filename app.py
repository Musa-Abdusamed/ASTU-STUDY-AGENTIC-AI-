"""ASTU Study Companion: Streamlit entry point and router."""
import logging

import streamlit as st

from core import accounts, auth, config, db, rag, tracing

st.set_page_config(page_title=config.APP_NAME, page_icon=":material/school:", layout="wide",
                   initial_sidebar_state="expanded")
logging.basicConfig(level=logging.INFO)


@st.cache_resource(show_spinner="Starting up...")
def bootstrap() -> bool:
    db.init_db()                 # tables + additive column migrations
    auth.ensure_admin()
    try:
        rag.backfill_chunk_doc_ids()   # repairs chunks uploaded before course-aware retrieval (idempotent)
    except Exception:
        logging.getLogger("astu").exception("chunk backfill skipped")
    tracing.init()
    return True


try:
    bootstrap()
except Exception as e:
    st.error(f"Startup failed: {e}")
    st.info("Check DATABASE_URL and other secrets (see README.md).")
    st.stop()

from ui import auth_pages, pages_admin, pages_courses, pages_flash, pages_plan, pages_progress, pages_quiz, pages_settings, pages_summary, sidebar, workspace  # noqa: E402
from ui.common import inject_css  # noqa: E402

inject_css()
user = st.session_state.get("user")
if not user:
    auth_pages.render()
    st.stop()

# refresh role/name from the database on every run so revoked admins lose access immediately
fresh = accounts.get_user(user["id"])
if not fresh:
    st.session_state.clear()
    st.rerun()
user = st.session_state.user = {**user, "name": fresh["name"], "role": fresh["role"]}

sidebar.render(user)
view = st.session_state.get("view", "workspace")
if view == "courses":
    pages_courses.render_courses(user)
elif view == "documents":
    pages_courses.render_documents(user)
elif view == "quizzes":
    pages_quiz.render(user)
elif view == "flashcards":
    pages_flash.render(user)
elif view == "summarizer":
    pages_summary.render(user)
elif view == "planner":
    pages_plan.render(user)
elif view == "progress":
    pages_progress.render(user)
elif view == "settings":
    pages_settings.render(user)
elif view == "admin":
    pages_admin.render(user)
else:
    workspace.render(user)
