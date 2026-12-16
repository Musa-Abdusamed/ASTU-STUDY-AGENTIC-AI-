import json
from datetime import timedelta

import pytest

from core import analytics, chats, courses, db, flashcards, pdfview, quizzes, rag, study
from tests.conftest import make_pdf
from tests.test_ui import app, by_label, clean_run, go, texts
from tests.test_phase2_services import ALL, MC, NU, SH, TF


@pytest.fixture
def fake_llm(monkeypatch):
    state = {"grade": {"score": 1, "feedback": "Mention the probabilities."}}

    def complete(prompt):
        if "strict university examiner" in prompt:
            return json.dumps(state["grade"])
        if '"cards"' in prompt:
            return json.dumps({"cards": [{"front": "What is a random variable?", "back": "A map from outcomes to numbers", "passage": 1},
                                         {"front": "Define expectation", "back": "Weighted average", "passage": 1}]})
        if "Summarize" in prompt or "Combine" in prompt:
            return "## Overview\nA concise summary."
        return json.dumps(ALL)
    monkeypatch.setattr(quizzes, "complete", complete)
    return state


# ---------------------------------------------------------------- navigation
def test_new_pages_are_in_the_sidebar_and_render(mkuser):
    at = clean_run(app(mkuser()))
    keys = {b.key for b in at.sidebar.button}
    assert {"nav_flashcards", "nav_summarizer", "nav_quizzes"} <= keys
    assert "Flashcards" in [t.value for t in go(at, "flashcards").title]
    assert "Chapter Summarizer" in [t.value for t in go(at, "summarizer").title]
    assert "Quizzes and Exams" in [t.value for t in go(at, "quizzes").title]


# ---------------------------------------------------------------- flashcards
def test_flashcard_generate_study_and_review(library, fake_llm):
    admin = library["admin"]
    at = go(app(admin), "flashcards")
    by_label(at.text_input, "Topic").set_value("random variable")
    by_label(at.button, "Generate flashcards").click().run()
    clean_run(at)
    assert flashcards.stats(admin["id"])["total"] == 2
    at.button(key=next(b.key for b in at.button if b.label == "Start session")).click().run()
    assert "What is a random variable?" in texts(at) or "What is a random variable?" in " ".join(m.value for m in at.markdown)
    assert "A map from outcomes" not in " ".join(m.value for m in at.markdown)             # back hidden until revealed
    by_label(at.button, "Show answer").click().run()
    assert "A map from outcomes to numbers" in " ".join(m.value for m in at.markdown)
    by_label(at.button, "I knew it").click().run()
    from sqlalchemy import select
    with db.session_scope() as s:
        assert sorted(c.box for c in s.scalars(select(db.Flashcard))) == [1, 2]


def test_flashcards_empty_state(mkuser):
    at = go(app(mkuser()), "flashcards")
    assert "No flashcards yet" in " ".join(m.value for m in at.markdown)


# ---------------------------------------------------------------- quiz page: all question types
def test_quiz_with_short_and_numeric_answers(library, fake_llm):
    admin = library["admin"]
    at = go(app(admin), "quizzes")
    by_label(at.text_input, "Topic").set_value("random variables")
    next(s for s in at.selectbox if s.label == "Type").select("all")
    by_label(at.button, "Generate quiz").click().run()
    clean_run(at)
    qid = at.session_state["active_quiz"]["id"]
    blob = json.dumps(at.session_state["active_quiz"])                                         # what the browser holds
    assert not any(secret in blob for secret in ("model_answer", "key_points", "Mean of 1..6", "Definition.", "probability-weighted"))
    at.radio(key=f"qz_{qid}_1").set_value("B")
    at.radio(key=f"qz_{qid}_2").set_value("A")
    at.text_area(key=f"qz_{qid}_3").set_value("It is the average of the values")
    at.text_input(key=f"qz_{qid}_4").set_value("3.5")
    by_label(at.button, "Submit answers").click().run()
    clean_run(at)
    assert [m.value for m in at.metric][:2] == ["5/6 points", "83%"]                           # 1+1+1(partial)+2
    assert "Mention the probabilities." in texts(at)


# ---------------------------------------------------------------- mock exam
def test_mock_exam_flow(library, fake_llm):
    admin = library["admin"]
    at = go(app(admin), "quizzes")
    next(t for t in at.text_area if t.label.startswith("Chapters")).set_value("Random variables\nBayes theorem")
    by_label(at.button, "Create mock exam").click().run()
    clean_run(at)
    assert "The timer starts when you press Begin" in texts(at)
    by_label(at.button, "Begin exam").click().run()
    clean_run(at)
    live = at.session_state["exam_live"]
    assert live["deadline"] > live["started_at"] and len(live["questions"]) == 4
    at.radio(key=f"ex_{live['id']}_1").set_value("B")
    by_label(at.button, "Submit exam").click().run()
    clean_run(at)
    assert quizzes.attempts(admin["id"])[0]["kind"] == "exam"
    assert "Time used:" in texts(at)


def test_late_exam_shows_warning(library, fake_llm):
    admin = library["admin"]
    at = go(app(admin), "quizzes")
    next(t for t in at.text_area if t.label.startswith("Chapters")).set_value("Random variables")
    by_label(at.button, "Create mock exam").click().run()
    by_label(at.button, "Begin exam").click().run()
    with db.session_scope() as s:
        s.get(db.Quiz, at.session_state["exam_live"]["id"]).started_at = db.utcnow() - timedelta(hours=3)
    by_label(at.button, "Submit exam").click().run()
    assert any("after the time limit" in w.value for w in at.warning)


def test_history_is_paginated_and_labels_exams(library, fake_llm):
    admin = library["admin"]
    for i in range(12):
        study.record_quiz(admin["id"], f"Topic {i}", 1, 2)
    study.record_quiz(admin["id"], "Final", 3, 4, kind="exam")
    at = go(app(admin), "quizzes")
    assert any(b.key == "hist_page_next" for b in at.button)
    labels = " ".join(e.label for e in at.expander)
    assert "Exam · Final" in labels and "Quiz · Topic" in labels
    at.button(key="hist_page_next").click().run()
    assert at.session_state["hist_page"] == 1


# ---------------------------------------------------------------- summarizer
def test_summarizer_page_summarizes_and_saves_pdf(mkuser, fake_llm):
    admin = mkuser("admin")
    rag.ingest_pdf(make_pdf([f"Page {i} about entropy and heat transfer " * 5 for i in range(1, 6)]), "thermo.pdf", admin["id"])
    at = go(app(admin), "summarizer")
    next(n for n in at.number_input if n.label == "From page").set_value(1)
    next(n for n in at.number_input if n.label.startswith("To page")).set_value(3)
    by_label(at.button, "Summarize").click().run()
    clean_run(at)
    assert "A concise summary." in texts(at)
    by_label(at.button, "Save as PDF note").click().run()
    assert study.list_notes(admin["id"])[0]["title"].startswith("Summary: thermo.pdf")


def test_summarizer_reports_empty_range(mkuser, fake_llm):
    admin = mkuser("admin")
    rag.ingest_pdf(make_pdf(["Only one page of text about entropy"]), "short.pdf", admin["id"])
    at = go(app(admin), "summarizer")
    next(n for n in at.number_input if n.label == "From page").set_value(50)
    next(n for n in at.number_input if n.label.startswith("To page")).set_value(60)
    by_label(at.button, "Summarize").click().run()
    assert any("No text was found" in e.value for e in at.error)


# ---------------------------------------------------------------- cited page viewer
def test_citation_card_offers_view_page_when_original_exists(library, mkuser):
    admin = library["admin"]
    did = library["docs"]["prob"]["id"]
    cid = chats.create_chat(admin["id"], "t")
    chats.add_message(admin["id"], cid, "user", "q")
    chats.add_message(admin["id"], cid, "assistant", "a", {"sources": [{"file": "probability.pdf", "page": 2, "document_id": did,
                                                                         "course": "STAT201", "score": 0.8, "snippet": "Bayes"}]})
    at = clean_run(app(admin, chat_id=cid))
    btn = next(b for b in at.button if b.key and b.key.startswith("vp_"))
    btn.click().run()
    clean_run(at)
    assert at.session_state["src_page"] == 2 and pdfview.render_page(admin, did, 2)[:4] == b"\x89PNG"


# ---------------------------------------------------------------- admin additions
def test_admin_analytics_and_retrieval_tester(library, mkuser):
    admin = library["admin"]
    student = mkuser()
    cid = chats.create_chat(student["id"], "t")
    chats.add_message(student["id"], cid, "user", "How do I bake injera?")
    chats.add_message(student["id"], cid, "assistant", "I couldn't find this in the selected course materials.", {"tools": ["search_uploaded_documents"]})
    at = go(app(admin), "admin")
    assert "How do I bake injera?" in json.dumps([g["question"] for g in analytics.knowledge_gaps(admin["id"])])
    by_label(at.text_input, "Test question").set_value("expected value weighted average")
    by_label(at.button, "Run retrieval").click().run()
    clean_run(at)
    assert "similarity" in " ".join(m.value for m in at.markdown) and "probability.pdf" in " ".join(m.value for m in at.markdown)


def test_admin_can_attach_original_status_is_listed(mkuser):
    admin = mkuser("admin")
    meta = rag.ingest_pdf(make_pdf(["Alpha beta gamma delta epsilon"]), "a.pdf", admin["id"], keep_original=False)
    at = go(app(admin), "admin")
    assert "original not stored" in texts(at)
    assert any("Attach original PDFs" in e.label for e in at.expander)


def test_student_cannot_reach_analytics(mkuser):
    at = app(mkuser(), view="admin")
    at.run()
    assert any("Administrators only" in e.value for e in at.error)
