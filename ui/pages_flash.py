"""Flashcards: generate from course material, study due cards with spaced repetition."""
import streamlit as st

from core import courses, flashcards
from ui.common import empty_state, ic, page_header


def _begin(user_id: int, topic) -> None:
    st.session_state.fc_queue = [c["id"] for c in flashcards.due_cards(user_id, topic)]
    st.session_state.fc_pos, st.session_state.fc_show, st.session_state.fc_known = 0, False, 0


def _answer(user_id: int, card_id: int, known: bool) -> None:
    flashcards.review(user_id, card_id, known)
    st.session_state.fc_known += int(known)
    st.session_state.fc_pos += 1
    st.session_state.fc_show = False


def _reveal() -> None:
    st.session_state.fc_show = True


def render(user: dict) -> None:
    uid = user["id"]
    page_header("Flashcards", "Generate cards from your course materials and review them with spaced repetition.")
    notice = st.session_state.pop("fc_notice", None)
    if notice:
        st.success(notice)
    stats = flashcards.stats(uid)
    c1, c2, c3 = st.columns(3)
    c1.metric("Cards", stats["total"])
    c2.metric("Due today", stats["due"])
    c3.metric("Mastered", stats["mastered"])
    t_study, t_make = st.tabs([f"{ic('school')} Study", f"{ic('add_circle')} Create and manage"])

    with t_study:
        topics = flashcards.topics(uid)
        if not topics:
            empty_state("style", "No flashcards yet", "Create cards in the next tab, or ask the assistant: Make flashcards on a topic.")
        else:
            opts = [None] + [t["topic"] for t in topics]
            topic = st.selectbox("Topic", opts, format_func=lambda t: "All due cards" if t is None else t)
            queue = st.session_state.get("fc_queue")
            if queue is None:
                st.button("Start session", type="primary", icon=ic("play_arrow"), on_click=_begin, args=(uid, topic),
                          disabled=stats["due"] == 0)
                if stats["due"] == 0:
                    st.success("Nothing is due right now. Come back tomorrow, or create more cards.")
            else:
                pos = st.session_state.fc_pos
                st.progress(min(pos / max(1, len(queue)), 1.0))
                if pos >= len(queue):
                    st.success(f"Session complete: you knew {st.session_state.fc_known} of {len(queue)} cards.")
                    st.button("Finish", on_click=lambda: st.session_state.pop("fc_queue", None))
                else:
                    card = next((c for c in flashcards.due_cards(uid, None, 500) if c["id"] == queue[pos]), None)
                    if card is None:
                        st.session_state.fc_pos += 1
                        st.rerun()
                    with st.container(border=True):
                        st.caption(f"Card {pos + 1} of {len(queue)} · {card['topic']} · box {card['box']} of 5")
                        st.markdown(f"### {card['front']}")
                        if st.session_state.fc_show:
                            st.divider()
                            st.markdown(card["back"])
                            if card["file"]:
                                st.caption(f"Source: {card['file']}" + (f", page {card['page']}" if card["page"] else ""))
                    if st.session_state.fc_show:
                        a, b = st.columns(2)
                        a.button("I knew it", icon=ic("check"), type="primary", width="stretch", on_click=_answer, args=(uid, card["id"], True))
                        b.button("Review again", icon=ic("replay"), width="stretch", on_click=_answer, args=(uid, card["id"], False))
                    else:
                        st.button("Show answer", icon=ic("visibility"), type="primary", on_click=_reveal)

    with t_make:
        accessible = courses.accessible_courses(user)
        opts = [None] + [c["id"] for c in accessible]
        label = {c["id"]: f"{c['code']} - {c['name']}" for c in accessible}
        with st.form("fc_make"):
            course_id = st.selectbox("Course", opts, format_func=lambda i: "All my courses" if i is None else label[i])
            topic = st.text_input("Topic", placeholder="For example: Bayes theorem")
            n = st.slider("Number of cards", 3, 25, 10)
            if st.form_submit_button("Generate flashcards", type="primary", icon=ic("auto_awesome")):
                if not topic.strip():
                    st.error("Enter a topic.")
                else:
                    try:
                        with st.spinner("Creating cards from the course materials..."):
                            cards = flashcards.generate(uid, courses.allowed_document_ids(user, course_id), topic.strip(), n, course_id)
                        st.session_state.pop("fc_queue", None)
                        st.session_state.fc_notice = f"Created {len(cards)} cards on '{topic.strip()}'. Open the Study tab to review them."
                        st.rerun()
                    except ValueError as e:
                        st.error("No course material was found for this topic." if str(e) == "no_material"
                                 else "The cards could not be generated. Please try again.")
                    except Exception:
                        st.error("The AI service is unavailable right now. Please try again shortly.")
        for t in flashcards.topics(uid):
            c1, c2 = st.columns([6, 1], vertical_alignment="center")
            c1.markdown(f"**{t['topic']}**  \n{t['total']} cards · {t['due']} due · {t['mastered']} mastered")
            if c2.button("", icon=ic("delete"), key=f"fcdel_{t['topic']}", type="tertiary", help="Delete this deck"):
                flashcards.delete_topic(uid, t["topic"])
                st.session_state.pop("fc_queue", None)
                st.rerun()
