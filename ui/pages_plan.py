"""Study Planner: persistent plans with dated tasks and completion tracking."""
from datetime import date

import streamlit as st

from core import courses, study
from ui.common import empty_state, human_date, ic, page_header


def _toggle(user_id: int, task_id: int, key: str) -> None:
    study.set_task_done(user_id, task_id, bool(st.session_state.get(key)))


def render(user: dict) -> None:
    uid = user["id"]
    page_header("Study Planner", "Plan what to study, tick tasks off, and keep track of your progress.")

    with st.expander(f"{ic('add_circle')} Create a study plan", expanded=not study.list_plans(uid)):
        accessible = courses.accessible_courses(user)
        opts = [None] + [c["id"] for c in accessible]
        label = {c["id"]: f"{c['code']} - {c['name']}" for c in accessible}
        with st.form("new_plan", clear_on_submit=True):
            title = st.text_input("Plan title", placeholder="Probability final exam")
            c1, c2 = st.columns(2)
            course_id = c1.selectbox("Course (optional)", opts, format_func=lambda i: "None" if i is None else label[i])
            target = c2.date_input("Target date (exam or deadline)", value=None, min_value=date.today())
            goal = st.text_area("Goal", placeholder="Score above 80 percent", height=70)
            tasks = st.text_area("Tasks, one per line (optionally 'YYYY-MM-DD | task')", height=130,
                                 placeholder="2026-12-20 | Read chapter 1\n2026-12-22 | Practice quiz on chapter 1")
            if st.form_submit_button("Save plan", type="primary"):
                if not title.strip():
                    st.error("Give the plan a title.")
                else:
                    study.add_plan(uid, title, "", target.isoformat() if target else "", goal, course_id,
                                   study.parse_tasks(tasks))
                    st.rerun()

    plans = study.list_plans(uid)
    if not plans:
        empty_state("event_note", "No study plans yet", "Create one above, or ask the assistant: Make me a 2-week study plan.")
        return
    today = date.today()
    for p in plans:
        with st.container(border=True):
            top, btn = st.columns([5, 1], vertical_alignment="center")
            top.markdown(f"#### {p['title']}")
            meta = [f"{p['done']}/{p['total']} tasks done"]
            if p["target_date"]:
                meta.append(f"target {p['target_date']}")
            if p["course_id"]:
                meta.append(courses.course_label(p["course_id"]))
            top.caption(" · ".join(meta))
            if btn.button("Delete", key=f"dp_{p['id']}", icon=ic("delete"), type="tertiary", width="stretch"):
                study.delete_plan(uid, p["id"])
                st.rerun()
            if p["goal"]:
                st.caption(f"Goal: {p['goal']}")
            st.progress(p["done"] / p["total"] if p["total"] else 0.0)
            for t in p["tasks"]:
                key = f"task_{t['id']}"
                c1, c2 = st.columns([6, 1.6], vertical_alignment="center")
                c1.checkbox(t["title"], value=t["done"], key=key, on_change=_toggle, args=(uid, t["id"], key))
                if t["due"]:
                    late = not t["done"] and t["due"] < today
                    c2.markdown(f"<span class='chip {'chip-warn' if late else ''}'>{'Overdue ' if late else ''}"
                                f"{t['due'].strftime('%d %b')}</span>", unsafe_allow_html=True)
            with st.form(f"add_task_{p['id']}", clear_on_submit=True):
                a, b, c = st.columns([5, 2, 1.2], vertical_alignment="bottom")
                title = a.text_input("Add a task", label_visibility="collapsed", placeholder="Add a task")
                due = b.date_input("Due", value=None, label_visibility="collapsed")
                if c.form_submit_button("Add", icon=ic("add")) and title.strip():
                    study.add_task(uid, p["id"], title, due)
                    st.rerun()
            if p["content"]:
                with st.expander("Plan notes"):
                    st.markdown(p["content"])
