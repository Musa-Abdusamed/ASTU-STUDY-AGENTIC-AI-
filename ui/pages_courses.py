"""My Courses and My Documents."""
import streamlit as st

from core import courses, study
from ui.common import empty_state, human_date, ic, page_header


def _open_course(course_id: int) -> None:
    st.session_state.update(view="workspace", chat_id=None, mode="course", course_sel=course_id, preset=None)


def _ask_about(filename: str, course_id) -> None:
    st.session_state.update(view="workspace", chat_id=None, mode="course", course_sel=course_id, preset=None,
                            pending_prompt=f"Summarize the main topics covered in the document \"{filename}\".")


def render_courses(user: dict) -> None:
    page_header("My Courses", "Enroll in a course to use its materials in the workspace, quizzes and study plans.")
    all_courses = courses.list_courses()
    if not all_courses:
        empty_state("school", "No courses yet",
                    "An administrator has not created any courses. General documents are still available to everyone.")
        return
    mine = set(courses.enrolled_ids(user["id"]))
    is_admin = user["role"] == "admin"
    for c in all_courses:
        enrolled = c["id"] in mine or is_admin
        with st.container(border=True):
            left, right = st.columns([4, 1.4], vertical_alignment="center")
            badge = "<span class='chip chip-ok'>Enrolled</span>" if c["id"] in mine else (
                "<span class='chip'>Administrator access</span>" if is_admin else "")
            left.markdown(f"**{c['code']}** · {c['name']} {badge}", unsafe_allow_html=True)
            left.caption(f"{c['description'] or 'No description.'}  ·  {c['documents']} document(s)")
            if enrolled:
                right.button("Open in workspace", key=f"open_{c['id']}", icon=ic("forum"), width="stretch",
                             on_click=_open_course, args=(c["id"],))
            if not is_admin:
                if c["id"] in mine:
                    if right.button("Leave course", key=f"leave_{c['id']}", type="tertiary", width="stretch"):
                        courses.unenroll(user["id"], c["id"])
                        st.rerun()
                elif right.button("Enroll", key=f"enroll_{c['id']}", type="primary", icon=ic("add"), width="stretch"):
                    courses.enroll(user["id"], c["id"])
                    st.rerun()


def render_documents(user: dict) -> None:
    page_header("My Documents", "Course materials you can use, and the study notes you have exported.")
    t_docs, t_notes = st.tabs([f"{ic('description')} Course materials", f"{ic('picture_as_pdf')} Saved notes"])
    with t_docs:
        accessible = courses.accessible_courses(user)
        opts = [None] + [c["id"] for c in accessible]
        label = {c["id"]: f"{c['code']} - {c['name']}" for c in accessible}
        sel = st.selectbox("Filter by course", opts, format_func=lambda i: "All available" if i is None else label[i])
        docs = courses.list_documents_for(user, sel)
        if not docs:
            empty_state("description", "No documents available",
                        "Enroll in a course (My Courses) or ask an administrator to upload materials.")
        for d in docs:
            with st.container(border=True):
                a, b = st.columns([4, 1.4], vertical_alignment="center")
                a.markdown(f"**{d['filename']}**")
                a.caption(f"{d['course']} · {d['pages']} pages · added {human_date(d['created'])}")
                b.button("Ask about it", key=f"ask_{d['id']}", icon=ic("forum"), width="stretch",
                         on_click=_ask_about, args=(d["filename"], d["course_id"]))
    with t_notes:
        notes = study.list_notes(user["id"])
        if not notes:
            empty_state("picture_as_pdf", "No saved notes",
                        "Ask the assistant to export notes as a PDF, for example: Export my notes on chapter 3.")
        for n in notes:
            c1, c2, c3 = st.columns([5, 1.6, 0.8], vertical_alignment="center")
            c1.markdown(f"**{n['title']}**  \n{human_date(n['created'])}")
            got = study.get_note(user["id"], n["id"])
            if got:
                c2.download_button("Download", got[1], file_name=f"{n['title'][:60]}.pdf", mime="application/pdf",
                                   icon=ic("download"), key=f"nd_{n['id']}", width="stretch")
            if c3.button("", icon=ic("delete"), key=f"dn_{n['id']}", type="tertiary", help="Delete note"):
                study.delete_note(user["id"], n["id"])
                st.rerun()
