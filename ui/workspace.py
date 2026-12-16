"""Center workspace (chat with the study agent) + collapsible right panel for context and sources."""
import html
from urllib.parse import urlparse

import streamlit as st

from core import chats, config, courses, tracing
from core.agent import AgentStream, ToolCall, ToolCallResult, build_agent, stream_events
from core.tools import MODES, TOOL_LABELS, ToolContext
from ui.common import ICON_BOT, ICON_USER, ic
from ui.source_viewer import open_source, render_if_requested

MODE_META = {
    "auto": ("Auto", "auto_awesome", "The assistant decides whether to use your course materials, the web, or both."),
    "course": ("Course materials", "menu_book", "Answers come only from your authorized course documents. No web access."),
    "web": ("Web research", "travel_explore", "Searches the web and cites every source. Course documents are not used."),
}
STEP_ICON = {"pending": "radio_button_unchecked", "running": "progress_activity", "completed": "check_circle",
             "failed": "error", "cancelled": "cancel"}
CARD_HEIGHT = 235  # pixels: every task card has exactly this height
CARDS = [
    ("Learn a Topic", "lightbulb", "auto", "Get a step-by-step explanation at your level.",
     "I want to learn a topic. Ask me which topic and my current level, then teach it step by step with examples."),
    ("Ask My Documents", "description", "course", "Questions answered from your course materials.",
     "Which course documents can I use here, and what kinds of questions can I ask about them?"),
    ("Research a Topic", "travel_explore", "web", "Search the web and get cited findings.",
     "I want to research a topic. Ask me for the topic and the angle I need, then search the web and cite the sources."),
    ("Test My Knowledge", "quiz", "auto", "Quizzes built from your materials.",
     "Quiz me. Ask me which topic and how many questions, then build a quiz from my course materials."),
    ("Create a Study Plan", "event_note", "auto", "A dated plan with tasks you can tick off.",
     "Help me create a study plan. Ask for my course, goal, exam date and available time, then save the plan with tasks."),
]
PRESETS = {
    "tutor": ("AI Tutor", "Learn any topic step by step. Tell me what you are studying and your level."),
    "research": ("Research Assistant", "Research a topic using the web, with sources you can open and check."),
}


def _start(mode: str, prompt: str) -> None:
    st.session_state.mode = mode
    st.session_state.pending_prompt = prompt


def _regenerate() -> None:
    st.session_state.regen = True


def _inspect(i: int) -> None:
    st.session_state.inspect_idx = i
    st.session_state.show_panel = True


def _save_feedback(user_id: int, message_id: int, key: str) -> None:
    chats.set_feedback(user_id, message_id, {1: 1, 0: -1}.get(st.session_state.get(key)))


# ------------------------------------------------------------------ rendering helpers
def _steps_md(steps: list[dict]) -> str:
    color = {"completed": "green", "failed": "red", "cancelled": "orange", "running": "blue", "pending": "gray"}
    return "\n".join(f":{color[s['status']]}[{ic(STEP_ICON[s['status']])}] {s['label']}" for s in steps)


def _domain(url: str) -> str:
    return urlparse(url).netloc.removeprefix("www.")


def _web_card(w: dict) -> None:
    with st.container(border=True):
        st.markdown(f"**[{w['title'] or _domain(w['url'])}]({w['url']})**")
        st.caption(_domain(w["url"]) + (f" · published {w['published']}" if w.get("published") else ""))
        if w.get("snippet"):
            st.caption(w["snippet"])


def _doc_card(src: dict, key: str = "") -> None:
    with st.container(border=True):
        st.markdown(f"**{src['file']}**")
        meta = [f"Page {src['page']}"] if src.get("page") else []
        if src.get("course"):
            meta.insert(0, src["course"])
        if src.get("score") is not None:
            meta.append(f"similarity {src['score']:.2f}")
        st.caption(" · ".join(meta))
        if src.get("snippet"):
            st.caption(f"“{src['snippet']}…”")
        if src.get("document_id") and isinstance(src.get("page"), int):
            st.button("View page", icon=ic("open_in_new"), key=f"vp_{key}_{src['document_id']}_{src['page']}",
                      on_click=open_source, args=(src["document_id"], src["page"]))


def _render_message(user: dict, m: dict, i: int, is_last: bool) -> None:
    with st.chat_message(m["role"], avatar=ICON_USER if m["role"] == "user" else ICON_BOT):
        st.markdown(m["content"])  # Markdown, LaTeX ($...$), and fenced code with highlighting
        if m["role"] != "assistant":
            return
        for ex in m["exports"]:
            from core import study
            got = study.get_note(user["id"], ex["id"])
            if got:
                st.download_button(f"Download {got[0]} (PDF)", data=got[1], icon=ic("download"),
                                   file_name=f"{got[0][:60]}.pdf", mime="application/pdf", key=f"dl_{m['id']}_{ex['id']}")
        if m["steps"]:
            with st.expander(f"{ic('account_tree')} Agent activity"):
                st.markdown(_steps_md(m["steps"]))
        cols = st.columns([1.2, 1.3, 1.3, 1.4, 3], vertical_alignment="center")
        with cols[0].popover("Copy", icon=ic("content_copy")):
            st.code(m["content"], language=None, wrap_lines=True)  # code blocks have a built-in copy button
        key = f"fb_{m['id']}"
        with cols[1]:
            st.feedback("thumbs", key=key, default={1: 1, -1: 0}.get(m["feedback"]),
                        on_change=_save_feedback, args=(user["id"], m["id"], key))
        if m["sources"] or m["web"]:
            cols[2].button("Sources", icon=ic("menu_book"), key=f"src_{m['id']}", on_click=_inspect, args=(i,))
        if is_last:
            cols[3].button("Regenerate", icon=ic("refresh"), key=f"regen_{m['id']}", on_click=_regenerate)
        cols[4].caption(m["created"].strftime("%d %b %Y, %H:%M"))


def _sources_panel(user: dict, chat: dict | None, scope_docs: list[dict], course_label: str, mode: str) -> None:
    st.markdown(f"##### {ic('layers')} Context")
    st.markdown(f"<span class='chip'>{html.escape(MODE_META[mode][0])}</span>", unsafe_allow_html=True)
    st.caption(f"Course: {course_label}")
    if mode != "web":
        with st.expander(f"Course materials in scope ({len(scope_docs)})"):
            if not scope_docs:
                st.caption("No documents available. Enroll in a course under My Courses.")
            for d in scope_docs[:30]:
                st.caption(f"{d['filename']} · {d['course']} · {d['pages']} pages")
    st.markdown(f"##### {ic('menu_book')} Sources")
    msgs = [m for m in (chat["messages"] if chat else [])]
    idx = st.session_state.get("inspect_idx")
    target = msgs[idx] if idx is not None and idx < len(msgs) else next(
        (m for m in reversed(msgs) if m["role"] == "assistant"), None)
    if not target or not (target["sources"] or target["web"]):
        st.caption("Sources appear here when the assistant uses your materials or the web.")
        return
    if target["sources"]:
        st.markdown("**Course documents**")
        for s in target["sources"]:
            _doc_card(s, str(target["id"]))
    if target["web"]:
        st.markdown("**Web sources**")
        for w in target["web"]:
            _web_card(w)


# ------------------------------------------------------------------ one agent turn
def _run_turn(user: dict, chat_id: int, history: list[dict], prompt: str, mode: str, course_id: int | None) -> bool:
    """Stream one agent turn into the page. Returns True when an assistant message was saved."""
    ctx = ToolContext.for_user(user, mode, course_id)
    steps = [{"label": "Understanding the question", "status": "completed"},
             {"label": f"Selecting knowledge source: {MODE_META[mode][0]}", "status": "completed"}]
    steps.append({"label": "Preparing the answer", "status": "pending"})
    with st.chat_message("assistant", avatar=ICON_BOT):
        box = st.status("Working on it", expanded=True)
        steps_ph, text_ph = box.empty(), st.empty()
        steps_ph.markdown(_steps_md(steps))
        current, used = "", []
        try:
            agent = build_agent(ctx)
            with tracing.turn("study_agent_turn", {"question": prompt},
                              {"mode": mode, "course_id": course_id, "role": user["role"]}) as run:
                for ev in stream_events(agent, prompt, history):
                    if isinstance(ev, ToolCall):
                        used.append(ev.tool_name)
                        steps.insert(-1, {"label": TOOL_LABELS.get(ev.tool_name, ev.tool_name), "status": "running",
                                          "id": ev.tool_id})
                        current = ""
                        text_ph.empty()
                    elif isinstance(ev, ToolCallResult):
                        failed = getattr(ev.tool_output, "is_error", False) or str(ev.tool_output.content).startswith("ERROR")
                        for s in steps:
                            if s.get("id") == ev.tool_id:
                                s["status"] = "failed" if failed else "completed"
                        if ev.tool_name in ("search_uploaded_documents", "web_search", "explain_topic", "summarize_chapter"):
                            steps.insert(-1, {"label": "Evaluating retrieved information", "status": "completed"})
                    elif isinstance(ev, AgentStream):
                        current = ev.response
                        steps[-1]["status"] = "running"
                        text_ph.markdown(current + " ▌")
                    steps_ph.markdown(_steps_md(steps))
                answer = current.strip() or "I couldn't produce an answer. Please try again."
                run.end(outputs={"answer": answer, "tools": used})
            steps[-1]["status"] = "completed"
            steps_ph.markdown(_steps_md(steps))
            text_ph.markdown(answer)
            box.update(label="Done", state="complete", expanded=False)
        except Exception as e:  # keep the UI alive on model / network / database problems
            for s in steps:
                if s["status"] == "running":
                    s["status"] = "failed"
                elif s["status"] == "pending":
                    s["status"] = "cancelled"
            steps_ph.markdown(_steps_md(steps))
            box.update(label="Stopped", state="error", expanded=True)
            msg = str(e)
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                st.error("The AI service is busy or the free quota is used up. Please wait a minute and try again.")
            elif isinstance(e, TimeoutError):
                st.error("The assistant took too long to respond. Please try again.")
            else:
                st.error("Something went wrong while answering. Please try again.")
            return False
    payload = {"sources": ctx.sources, "web": ctx.web_sources, "exports": ctx.exports,
               "steps": [{"label": s["label"], "status": s["status"]} for s in steps], "tools": used}
    chats.add_message(user["id"], chat_id, "assistant", answer, payload)
    return True


# ------------------------------------------------------------------ page
def render(user: dict) -> None:
    ss = st.session_state
    ss.setdefault("mode", "auto")
    ss.setdefault("show_panel", True)
    chat_id = ss.get("chat_id")
    chat = chats.get_chat(user["id"], chat_id) if chat_id else None
    if chat_id and not chat:
        ss.chat_id, chat_id = None, None
    history = chat["messages"] if chat else []

    # ---- header: knowledge source + course scope + panel toggle
    accessible = courses.accessible_courses(user)
    course_ids = [None] + [c["id"] for c in accessible]
    names = {c["id"]: f"{c['code']} - {c['name']}" for c in accessible}
    if ss.get("course_sel") not in course_ids:
        ss.course_sel = None
    h1, h2, h3 = st.columns([3, 3, 1.2], vertical_alignment="bottom")
    h1.segmented_control("Knowledge source", list(MODE_META), key="mode", required=True,
                         format_func=lambda m: f"{ic(MODE_META[m][1])} {MODE_META[m][0]}")
    h2.selectbox("Course", course_ids, key="course_sel", disabled=ss["mode"] == "web",
                 format_func=lambda i: "All my courses" if i is None else names[i])
    h3.toggle("Sources panel", key="show_panel")
    mode, course_id = ss["mode"], (None if ss["mode"] == "web" else ss.get("course_sel"))
    st.caption(MODE_META[mode][2])
    scope_docs = courses.list_documents_for(user, course_id) if mode != "web" else []
    course_label = names.get(course_id, "All my courses") if mode != "web" else "Not used in web mode"

    center, right = st.columns([3, 1.25], gap="large") if ss["show_panel"] else (st.container(), None)

    # ---- regenerate / retry bookkeeping
    prompt, add_user = None, True
    if ss.pop("regen", False) and chat and history:
        if history[-1]["role"] == "assistant":
            chats.drop_last_assistant(user["id"], chat_id)
            history = history[:-1]
        if history and history[-1]["role"] == "user":
            prompt, add_user, history = history[-1]["content"], False, history[:-1]

    with center:
        if not history and prompt is None:
            title, sub = PRESETS.get(ss.get("preset"), ("What would you like to learn today?",
                                     "Your personal academic assistant is ready to help you understand, research, "
                                     "and master your courses."))
            st.markdown(f"<div class='hero-title'>{html.escape(title)}</div><div class='hero-sub'>{html.escape(sub)}</div>",
                        unsafe_allow_html=True)
            cols = st.columns(len(CARDS))
            for col, (label, icon, cmode, desc, seed) in zip(cols, CARDS):
                with col, st.container(border=True, height=CARD_HEIGHT):
                    st.markdown(ic(icon))
                    st.markdown(f"<div class='card-title'>{html.escape(label)}</div>"
                                f"<div class='card-desc'>{html.escape(desc)}</div>", unsafe_allow_html=True)
                    st.button("Start", key=f"card_{label}", width="stretch", on_click=_start, args=(cmode, seed))
        for i, m in enumerate(history):
            _render_message(user, m, i, is_last=(i == len(history) - 1 and m["role"] == "assistant"))
        if history and history[-1]["role"] == "user" and prompt is None:
            st.warning("This question has no answer yet.")
            st.button("Retry", icon=ic("refresh"), on_click=_regenerate)

    typed = st.chat_input("Ask a question, request a quiz, a summary or a study plan...")
    prompt = prompt or typed or ss.pop("pending_prompt", None)

    if prompt:
        if chats.messages_today(user["id"]) >= config.DAILY_MESSAGE_LIMIT and add_user:
            with center:
                st.warning(f"Daily limit of {config.DAILY_MESSAGE_LIMIT} messages reached. Try again tomorrow.")
        else:
            if not chat_id:
                chat_id = chats.create_chat(user["id"], prompt, course_id, mode)
                ss.chat_id = chat_id
            else:
                chats.update_scope(user["id"], chat_id, mode, course_id)
            if add_user:
                chats.add_message(user["id"], chat_id, "user", prompt)
            with center:
                if add_user:
                    with st.chat_message("user", avatar=ICON_USER):
                        st.markdown(prompt)
                saved = _run_turn(user, chat_id, history, prompt, mode, course_id)
            ss.inspect_idx = None
            if saved:
                st.rerun()
            return

    if right is not None:
        with right:
            _sources_panel(user, chat, scope_docs, course_label, mode)
    render_if_requested(user)
