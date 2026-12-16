"""Administration: documents, courses, users and password help. Server-side role check on every render."""
import streamlit as st
from sqlalchemy import select

from core import analytics, config, courses, mailer, pdfview, rag
from core.db import DocumentFile, PDFDocument, User, session_scope
from ui.common import empty_state, human_date, ic, page_header, paginate


def render(user: dict) -> None:
    if user.get("role") != "admin":          # never rely on the hidden menu alone
        st.error("Administrators only.")
        return
    page_header("Administration", "Manage course materials, courses and users.")
    t_docs, t_courses, t_users, t_stats, t_tune, t_mail = st.tabs([f"{ic('description')} Documents", f"{ic('school')} Courses", f"{ic('group')} Users", f"{ic('insights')} Analytics", f"{ic('tune')} Retrieval test", f"{ic('mail')} Email"])

    with t_docs:
        cs = courses.list_courses()
        opts = [None] + [c["id"] for c in cs]
        label = {c["id"]: f"{c['code']} - {c['name']}" for c in cs}
        course_id = st.selectbox("Assign uploads to course", opts, format_func=lambda i: "General (everyone)" if i is None else label[i])
        files = st.file_uploader(f"Upload PDF documents (max {config.MAX_UPLOAD_MB} MB each)", type="pdf", accept_multiple_files=True)
        if files and st.button("Process and add to knowledge base", type="primary", icon=ic("upload")):
            for f in files:
                with st.status(f"Processing {f.name}", expanded=False) as status:
                    try:
                        r = rag.ingest_pdf(f.getvalue(), f.name, user["id"], course_id)
                        status.update(label=f"{f.name}: {r['pages']} pages, {r['chunks']} chunks"
                                      + ("" if r["original_stored"] else " (original not stored: file over the size limit)"), state="complete")
                    except Exception as e:
                        status.update(label=f"{f.name}: {e}", state="error")

        st.subheader("Knowledge base")
        with session_scope() as s:
            stored = set(s.scalars(select(DocumentFile.document_id)))
            docs = [(d.id, d.filename, d.pages, d.chunks, d.course_id, d.created_at)
                    for d in s.scalars(select(PDFDocument).order_by(PDFDocument.created_at.desc()))]
        if not docs:
            empty_state("description", "No documents yet", "Upload PDFs above.")
        for did, name, pages, chunks, cid, created in paginate(docs, 8, "adm_docs"):
            with st.container(border=True):
                a, b, c = st.columns([4, 3, 0.8], vertical_alignment="center")
                a.markdown(f"**{name}**")
                a.caption(f"{pages} pages · {chunks} chunks · {human_date(created)}" + ("" if chunks else " · incomplete upload") + (" · original stored" if did in stored else " · original not stored"))
                new = b.selectbox("Course", opts, index=opts.index(cid) if cid in opts else 0, key=f"dc_{did}",
                                  format_func=lambda i: "General (everyone)" if i is None else label[i],
                                  label_visibility="collapsed")
                if new != cid:
                    courses.set_document_course(did, new)
                    st.rerun()
                if c.button("", icon=ic("delete"), key=f"deldoc_{did}", type="tertiary", help="Remove from knowledge base"):
                    rag.delete_document(did)
                    st.rerun()

        missing = [(d[0], d[1]) for d in docs if d[0] not in stored]
        if missing:
            with st.expander(f"Attach original PDFs ({len(missing)} documents without one)"):
                st.caption("Lets students open the cited page. The file must be identical to the one indexed (checksum is verified).")
                pick = st.selectbox("Document", [m[0] for m in missing], format_func=lambda i: dict(missing)[i])
                orig = st.file_uploader("The original PDF", type="pdf", key="attach_orig")
                if orig and st.button("Attach original", icon=ic("attach_file")):
                    try:
                        rag.attach_original(pick, orig.getvalue())
                        st.success("Attached.")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))

    with t_courses:
        with st.form("new_course", clear_on_submit=True):
            c1, c2 = st.columns([1, 3])
            code = c1.text_input("Code", placeholder="STAT201")
            name = c2.text_input("Name", placeholder="Probability and Statistics")
            desc = st.text_area("Description", height=70)
            if st.form_submit_button("Create course", type="primary", icon=ic("add")):
                try:
                    courses.create_course(code, name, desc)
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
        for c in courses.list_courses():
            with st.expander(f"{c['code']} · {c['name']} ({c['documents']} documents)"):
                with st.form(f"edit_{c['id']}"):
                    n = st.text_input("Name", value=c["name"], key=f"cn_{c['id']}")
                    d = st.text_area("Description", value=c["description"], key=f"cd_{c['id']}", height=70)
                    a, b = st.columns(2)
                    if a.form_submit_button("Save changes"):
                        courses.update_course(c["id"], n, d)
                        st.rerun()
                    if b.form_submit_button("Delete course"):
                        courses.delete_course(c["id"])  # its documents become general, nothing is lost
                        st.rerun()

    with t_users:
        with session_scope() as s:
            users = [(u.id, u.name, u.email, u.role, u.created_at) for u in s.scalars(select(User).order_by(User.created_at.desc()))]
        st.metric("Registered users", len(users))
        st.dataframe([{"name": n, "email": e, "role": r, "joined": human_date(j)}
                      for _i, n, e, r, j in paginate(users, 25, "adm_users")], width="stretch", hide_index=True)

    with t_stats:
        import pandas as pd
        o = analytics.overview(user["id"])
        c1, c2, c3 = st.columns(3)
        c1.metric("Users", o["users"])
        c2.metric("Active this week", o["active_7d"])
        c3.metric("Questions asked", o["questions"])
        st.subheader("Answer feedback")
        rated = o["helpful"] + o["not_helpful"]
        f1, f2, f3, f4 = st.columns(4)
        f1.metric("Likes", o["helpful"])
        f2.metric("Dislikes", o["not_helpful"])
        f3.metric("Rated answers", rated)
        f4.metric("Satisfaction", f"{round(100 * o['helpful'] / rated)}%" if rated else "-")
        daily = analytics.feedback_per_day(user["id"])
        if daily:
            import pandas as pd
            st.bar_chart(pd.DataFrame(daily).set_index("day")[["likes", "dislikes"]])
        pick = st.segmented_control("Show", ["all", "liked", "disliked"], default="disliked", key="fb_filter",
                                    format_func=lambda x: {"all": "All rated answers", "liked": "Liked", "disliked": "Disliked"}[x])
        rows = analytics.feedback_rows(user["id"], {"liked": 1, "disliked": -1}.get(pick))
        if not rows:
            st.caption("No rated answers in this view yet.")
        for r in paginate(rows, 8, "fb_page"):
            with st.container(border=True):
                st.markdown(f"{ic('thumb_up') if r['rating'] == 1 else ic('thumb_down')} **{r['question'] or '(question not found)'}**")
                st.caption(f"{r['mode']} mode · {human_date(r['when'])}")
                st.caption(r["answer"])
        st.subheader("Questions per day (last 14 days)")
        if o["per_day"]:
            st.bar_chart(pd.DataFrame(o["per_day"], columns=["day", "questions"]).set_index("day"))
        else:
            st.caption("No questions yet.")
        left, right = st.columns(2)
        with left:
            st.subheader("Most used tools")
            tools = analytics.tool_usage(user["id"])
            if tools:
                st.bar_chart(pd.DataFrame(tools, columns=["tool", "calls"]).set_index("tool"))
            else:
                st.caption("No tool usage yet.")
        with right:
            st.subheader("Knowledge gaps")
            st.caption("Questions the assistant could not answer from course materials: consider uploading material on these.")
            gaps = analytics.knowledge_gaps(user["id"])
            if gaps:
                st.dataframe([{"question": g["question"], "when": human_date(g["when"])} for g in gaps], hide_index=True, width="stretch")
            else:
                st.caption("None recorded.")

    with t_tune:
        st.caption(f"Shows what retrieval returns with raw similarity scores. Current RETRIEVAL_MIN_SCORE = {config.RETRIEVAL_MIN_SCORE}. "
                   "Try relevant and irrelevant questions, then set the floor between their scores.")
        with st.form("tune"):
            q = st.text_input("Test question")
            cid = st.selectbox("Course", [None] + [c["id"] for c in courses.list_courses()],
                               format_func=lambda i: "All documents" if i is None else next(f"{c['code']}" for c in courses.list_courses() if c["id"] == i))
            if st.form_submit_button("Run retrieval", icon=ic("search")) and q.strip():
                st.session_state.tune_rows = analytics.test_retrieval(user["id"], q.strip(), cid)
        for r in st.session_state.get("tune_rows", []):
            with st.container(border=True):
                st.markdown(f"**{r['file']}** · page {r['page']} · similarity **{r['score']:.3f}**")
                st.caption(r["text"][:400])

    with t_mail:
        st.markdown("##### Password-reset e-mail")
        if mailer.is_configured():
            st.success(f"E-mail is configured. Messages are sent from {config.SMTP_FROM} through {config.SMTP_HOST}:{config.SMTP_PORT}.")
        else:
            st.error("E-mail is NOT configured, so students cannot receive reset codes. Add the SMTP settings to Secrets "
                     "(see the setup guide below) and reboot the app.")
        err = mailer.LAST_ERROR
        if err["message"]:
            st.warning(f"Last sending error: {err['message']}")
        with st.form("mail_test"):
            to = st.text_input("Send a test e-mail to", value=user.get("email", ""))
            if st.form_submit_button("Send test e-mail", icon=ic("send"), disabled=not mailer.is_configured()):
                ok, msg = mailer.send_test(to.strip())
                (st.success if ok else st.error)(msg)
        with st.expander("Setup guide (Gmail or Brevo)"):
            st.markdown("""
**Gmail** (simplest): turn on 2-step verification for the Google account, then create an *App password*
(Google Account > Security > App passwords). In Streamlit Secrets add:

```toml
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = "587"
SMTP_USER = "yourname@gmail.com"
SMTP_PASSWORD = "the-16-letter-app-password"
SMTP_FROM = "ASTU Study Companion <yourname@gmail.com>"
```

**Brevo** (free, 300 e-mails per day, better for many students): create an account, verify your sender address, then use the SMTP
details shown under *SMTP and API* (host `smtp-relay.brevo.com`, port 587, your SMTP login and key).

Reboot the app after saving Secrets, then press *Send test e-mail*.
""")
