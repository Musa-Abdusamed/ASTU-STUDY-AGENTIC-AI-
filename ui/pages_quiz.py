"""Quizzes and timed mock exams: generate from course materials, answer, get graded, review history."""
from datetime import datetime, timezone

import streamlit as st

from core import courses, exams, quizzes
from core.db import utcnow
from ui.common import empty_state, human_date, ic, page_header, paginate

KIND_LABEL = {"mcq": "Multiple choice", "true_false": "True / false", "mixed": "Mixed (choice + true/false)",
              "short": "Short answer (AI graded)", "numeric": "Numerical", "all": "All question types"}
TYPE_LABEL = {"mcq": "Multiple choice", "true_false": "True / false", "short": "Short answer", "numeric": "Numerical"}


def _reset(*keys: str) -> None:
    for k in keys:
        st.session_state.pop(k, None)


def _answer_widgets(quiz_id: int, questions: list[dict], prefix: str) -> dict:
    answers = {}
    for i, q in enumerate(questions, 1):
        key, label = f"{prefix}_{quiz_id}_{i}", f"{i}. {q['q']}"
        if q["type"] in ("mcq", "true_false"):
            answers[i] = st.radio(label, list(q["options"]), index=None, key=key,
                                  format_func=lambda k, o=q["options"]: f"{k}. {o[k]}")
        elif q["type"] == "numeric":
            answers[i] = st.text_input(label + (f"  (unit: {q['unit']})" if q.get("unit") else ""), key=key,
                                       placeholder="Type a number")
        else:
            answers[i] = st.text_area(label, key=key, height=100, placeholder="Write your answer in your own words")
    return {i: a for i, a in answers.items() if a}


def result_view(res: dict) -> None:
    c1, c2, c3 = st.columns(3)
    c1.metric("Score", f"{res['score']}/{res['total']} points")
    c2.metric("Percent", f"{res['pct']}%" if "pct" in res else f"{round(100 * res['score'] / res['total'])}%")
    c3.metric("Weak subtopics", len(res.get("weak", [])))
    if res.get("late"):
        st.warning("This exam was submitted after the time limit.")
    if res.get("elapsed_s") is not None:
        st.caption(f"Time used: {res['elapsed_s'] // 60} min {res['elapsed_s'] % 60} s of {res['limit_s'] // 60} min")
    if res.get("by_subtopic"):
        st.dataframe([{"subtopic": k, "points": f"{v['points']}/{v['max']}", "percent": v["pct"]}
                      for k, v in res["by_subtopic"].items()], hide_index=True, width="stretch")
    if res.get("weak"):
        st.warning("Review: " + ", ".join(res["weak"]))
    for it in res["items"]:
        with st.container(border=True):
            icon = "check_circle" if it["ok"] else ("remove_circle" if it.get("points") else "cancel")
            st.markdown(f"{ic(icon)} **Q{it['n']}. {it['q']}**  ·  {it.get('points', int(it['ok']))}/{it.get('max_points', 1)} point(s)")
            mine = it.get("your")
            if it["type"] in ("mcq", "true_false") and mine:
                mine = f"{mine}. {it['options'].get(mine, '')}"
            st.caption(f"Your answer: {mine or 'No answer'}")
            if not it["ok"]:
                corr = it["correct"]
                if it["type"] in ("mcq", "true_false") and corr in it.get("options", {}):
                    corr = f"{corr}. {it['options'][corr]}"
                st.caption(f"Correct answer: {corr}")
            for extra in (it.get("feedback"), it.get("explanation")):
                if extra:
                    st.caption(extra)


@st.fragment(run_every=1)
def _countdown(deadline: datetime) -> None:
    left = int((deadline - utcnow()).total_seconds())
    if left <= 0:
        st.error("Time is up. Submit your answers now.")
    else:
        st.metric("Time left", f"{left // 60:02d}:{left % 60:02d}")


def _course_picker(user: dict, key: str):
    accessible = courses.accessible_courses(user)
    opts = [None] + [c["id"] for c in accessible]
    label = {c["id"]: f"{c['code']} - {c['name']}" for c in accessible}
    return st.selectbox("Course", opts, key=key, format_func=lambda i: "All my courses" if i is None else label[i])


def _friendly(e: Exception) -> str:
    if isinstance(e, ValueError):
        m = str(e)
        return ("No course material was found for this topic and course." if m == "no_material"
                else "It could not be generated. Please try again." if m == "generation_failed" else m)
    return "The AI service is unavailable right now. Please try again in a moment."


def _tab_quiz(user: dict) -> None:
    res, quiz = st.session_state.get("quiz_result"), st.session_state.get("active_quiz")
    if res:
        result_view(res)
        st.button("New quiz", icon=ic("add"), type="primary", on_click=_reset, args=("active_quiz", "quiz_result"))
    elif quiz:
        st.subheader(quiz["topic"])
        with st.form("quiz_form"):
            answers = _answer_widgets(quiz["id"], quiz["questions"], "qz")
            if st.form_submit_button("Submit answers", type="primary"):
                with st.spinner("Grading..."):
                    st.session_state.quiz_result = quizzes.grade(user["id"], quiz["id"], answers)
                st.rerun()
        st.button("Cancel", on_click=_reset, args=("active_quiz",), type="tertiary")
    else:
        with st.form("quiz_setup"):
            course_id = _course_picker(user, "qz_course")
            topic = st.text_input("Topic", placeholder="For example: conditional probability")
            c1, c2, c3 = st.columns(3)
            n = c1.slider("Questions", 3, 15, 5)
            diff = c2.select_slider("Difficulty", quizzes.DIFFICULTIES, value="medium")
            kinds = c3.selectbox("Type", list(KIND_LABEL), format_func=KIND_LABEL.get)
            if st.form_submit_button("Generate quiz", type="primary", icon=ic("auto_awesome")):
                if not topic.strip():
                    st.error("Enter a topic.")
                else:
                    try:
                        with st.spinner("Building your quiz from the course materials..."):
                            st.session_state.active_quiz = quizzes.create_quiz(
                                user["id"], courses.allowed_document_ids(user, course_id), topic.strip(), n, diff, kinds, course_id)
                        st.rerun()
                    except Exception as e:
                        st.error(_friendly(e))


def _tab_exam(user: dict) -> None:
    res, live, ready = (st.session_state.get(k) for k in ("exam_result", "exam_live", "exam_ready"))
    if res:
        result_view(res)
        st.button("New exam", icon=ic("add"), type="primary", on_click=_reset, args=("exam_result", "exam_live", "exam_ready"))
    elif live:
        st.subheader(live["topic"])
        _countdown(live["deadline"])
        with st.form("exam_form"):
            answers = _answer_widgets(live["id"], live["questions"], "ex")
            if st.form_submit_button("Submit exam", type="primary"):
                with st.spinner("Grading your exam..."):
                    st.session_state.exam_result = exams.submit_exam(user["id"], live["id"], answers)
                st.rerun()
    elif ready:
        st.subheader(ready["topic"])
        st.write(f"{ready['n']} questions · {ready['points']} points · {ready['minutes']} minutes. "
                 "The timer starts when you press Begin and is checked on the server.")
        a, b = st.columns(2)
        if a.button("Begin exam", type="primary", icon=ic("play_arrow"), width="stretch"):
            st.session_state.exam_live = exams.start_exam(user["id"], ready["id"])
            st.rerun()
        b.button("Cancel", width="stretch", on_click=_reset, args=("exam_ready",))
    else:
        with st.form("exam_setup"):
            course_id = _course_picker(user, "ex_course")
            topics = st.text_area("Chapters or topics (one per line)", height=110,
                                  placeholder="Random variables\nConditional probability\nBayes theorem")
            c1, c2, c3 = st.columns(3)
            n = c1.slider("Questions", 5, 30, 10)
            minutes = c2.slider("Minutes", 10, 120, 30, step=5)
            diff = c3.select_slider("Difficulty", quizzes.DIFFICULTIES, value="medium")
            if st.form_submit_button("Create mock exam", type="primary", icon=ic("assignment")):
                try:
                    with st.spinner("Building the exam..."):
                        st.session_state.exam_ready = exams.create_exam(
                            user["id"], courses.allowed_document_ids(user, course_id), topics.splitlines(), n, minutes, diff, course_id)
                    st.rerun()
                except Exception as e:
                    st.error(_friendly(e))


def _tab_history(user: dict) -> None:
    rows = quizzes.attempts(user["id"])
    if not rows:
        empty_state("history", "No attempts yet", "Your graded quizzes and exams appear here, including those taken in chat.")
        return
    for r in paginate(rows, 10, "hist_page"):
        tag = "Exam" if r["kind"] == "exam" else "Quiz"
        with st.expander(f"{tag} · {r['topic']} · {r['score']}/{r['total']} ({r['pct']}%) · {human_date(r['at'])}"):
            if r["weak"]:
                st.caption("Weak subtopics: " + r["weak"].replace(",", ", "))
            review = quizzes.attempt_review(user["id"], r["id"])
            if review:
                result_view({**review, "pct": round(100 * review["score"] / review["total"]), "weak": []})
            else:
                st.caption("Question details are not available for this attempt.")


def render(user: dict) -> None:
    page_header("Quizzes and Exams", "Test your knowledge with questions generated from your own course materials.")
    t1, t2, t3 = st.tabs([f"{ic('edit_note')} Quiz", f"{ic('assignment')} Mock exam", f"{ic('history')} History"])
    with t1:
        _tab_quiz(user)
    with t2:
        _tab_exam(user)
    with t3:
        _tab_history(user)
