"""Chapter Summarizer."""
import streamlit as st

from core import courses, study, summaries
from core.pdf_export import build_pdf
from ui.common import empty_state, ic, page_header


def render(user: dict) -> None:
    page_header("Chapter Summarizer", "Pick a document and a page range for a section-by-section summary with definitions and formulas.")
    docs = courses.list_documents_for(user)
    if not docs:
        empty_state("description", "No documents available", "Enroll in a course or ask an administrator to upload materials.")
        return
    by_id = {d["id"]: d for d in docs}
    with st.form("sum_form"):
        doc_id = st.selectbox("Document", list(by_id), format_func=lambda i: f"{by_id[i]['filename']} ({by_id[i]['course']})")
        c1, c2 = st.columns(2)
        start = c1.number_input("From page", min_value=1, value=1, step=1)
        end = c2.number_input(f"To page (at most {summaries.MAX_PAGES} pages at a time)", min_value=1, value=10, step=1)
        focus = st.text_input("Focus (optional)", placeholder="For example: definitions and formulas")
        go = st.form_submit_button("Summarize", type="primary", icon=ic("auto_awesome"))
    if go:
        try:
            with st.spinner("Reading the pages and writing the summary..."):
                st.session_state.summary = {**summaries.summarize_range(user, doc_id, int(start), int(end), focus),
                                            "doc": by_id[doc_id]["filename"]}
        except ValueError as e:
            st.error("No text was found on those pages." if str(e) == "no_text" else str(e))
        except Exception:
            st.error("The AI service is unavailable right now. Please try again shortly.")
    out = st.session_state.get("summary")
    if out:
        st.subheader(f"{out['doc']} · pages {out['pages'][0]}-{out['pages'][1]}")
        st.markdown(out["markdown"])
        if st.button("Save as PDF note", icon=ic("picture_as_pdf")):
            title = f"Summary: {out['doc'][:60]} p.{out['pages'][0]}-{out['pages'][1]}"
            study.save_note(user["id"], title, build_pdf(title, out["markdown"], author=user["name"]))
            st.success("Saved. Find it under My Documents > Saved notes.")
