"""Learning Progress dashboard built from real stored data."""
import pandas as pd
import streamlit as st

from core import study
from ui.common import empty_state, human_date, ic, page_header


def render(user: dict) -> None:
    page_header("Learning Progress", "Your topics, quiz results, weak areas and what to study next.")
    r = study.progress_report(user["id"])
    done = [t for t in r["topics"] if t["status"] == "completed"]
    avg = round(sum(q["pct"] for q in r["quizzes"]) / len(r["quizzes"])) if r["quizzes"] else None
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Topics completed", len(done))
    c2.metric("Quizzes taken", len(r["quizzes"]))
    c3.metric("Average score", f"{avg}%" if avg is not None else "-")
    c4.metric("Tasks done", f"{r['tasks_done']}/{r['tasks_total']}")

    st.subheader(f"{ic('flag')} What to study next")
    for rec in r["recommendations"]:
        st.markdown(f"- {rec}")

    left, right = st.columns(2)
    with left:
        st.subheader("Quiz performance by topic")
        if r["quiz_summary"]:
            st.bar_chart(pd.DataFrame(r["quiz_summary"]).set_index("topic")["avg_pct"], y_label="Average score (%)")
        else:
            empty_state("quiz", "No quizzes yet", "Take a quiz to see your results here.")
    with right:
        st.subheader("Score trend")
        if r["quizzes"]:
            st.line_chart(pd.DataFrame({"score %": [q["pct"] for q in r["quizzes"]]}))
        else:
            empty_state("monitoring", "No data yet", "Your scores over time will appear here.")

    if r["weak_areas"] or r["weak_topics"]:
        st.subheader(f"{ic('warning')} Needs attention")
        for w, n in r["weak_areas"]:
            st.markdown(f"- **{w}**: missed {n} time(s)")
        for t in r["weak_topics"]:
            st.markdown(f"- **{t}**: latest quiz below {study.WEAK_THRESHOLD}%")
    if r["tasks_overdue"]:
        st.subheader(f"{ic('schedule')} Overdue tasks")
        for t in r["tasks_overdue"]:
            st.markdown(f"- {t['title']} (due {t['due'].strftime('%d %b')})")
    if r["topics"]:
        st.subheader("Topics")
        st.dataframe([{"topic": t["topic"], "course": t["course"], "status": t["status"],
                       "updated": human_date(t["updated"])} for t in r["topics"]], width="stretch", hide_index=True)
