import json

import pytest

from core import courses, quizzes, study


def fake_quiz(monkeypatch, payload):
    monkeypatch.setattr(quizzes, "complete", lambda prompt: payload if isinstance(payload, str) else json.dumps(payload))


MCQ = {"questions": [
    {"type": "mcq", "q": "What does a random variable map?", "options": {"A": "Numbers to outcomes", "B": "Outcomes to numbers", "C": "Words", "D": "Nothing"},
     "answer": "B", "explanation": "It maps outcomes to numbers.", "subtopic": "definitions"},
    {"type": "true_false", "q": "Expected value is a weighted average.", "answer": "True", "explanation": "Yes.", "subtopic": "expectation"},
    {"type": "mcq", "q": "Bayes relates?", "options": {"A": "x", "B": "y", "C": "Conditional probability", "D": "z"}, "answer": "C",
     "explanation": "Conditional probability.", "subtopic": "bayes"},
]}


# ---------------------------------------------------------------- quizzes
def test_create_quiz_hides_answers_and_normalizes_true_false(mkuser, library, monkeypatch):
    fake_quiz(monkeypatch, "```json\n" + json.dumps(MCQ) + "\n```")                 # tolerate code fences
    u = library["admin"]
    q = quizzes.create_quiz(u["id"], courses.allowed_document_ids(u), "random variables", 3, "medium", "mixed")
    assert len(q["questions"]) == 3
    assert all("answer" not in x and "explanation" not in x for x in q["questions"])   # key never leaves the server
    assert q["questions"][1]["options"] == {"A": "True", "B": "False"}


def test_malformed_questions_are_dropped_and_retry_then_fail(mkuser, library, monkeypatch):
    fake_quiz(monkeypatch, "not json at all")
    u = library["admin"]
    with pytest.raises(ValueError, match="generation_failed"):
        quizzes.create_quiz(u["id"], courses.allowed_document_ids(u), "random variables")
    bad = {"questions": [{"q": "x", "options": {"A": "1", "B": "2"}, "answer": "A"}, {"q": "ok", "options": {"A": "1", "B": "2", "C": "3", "D": "4"}, "answer": "Z"}]}
    fake_quiz(monkeypatch, bad)
    with pytest.raises(ValueError, match="generation_failed"):
        quizzes.create_quiz(u["id"], courses.allowed_document_ids(u), "random variables")


def test_quiz_uses_only_authorized_passages(mkuser, library, monkeypatch):
    seen = {}
    monkeypatch.setattr(quizzes, "complete", lambda prompt: seen.setdefault("prompt", prompt) and json.dumps(MCQ))
    s = mkuser()                                                     # not enrolled in the probability course
    quizzes.create_quiz(s["id"], courses.allowed_document_ids(s), "random variable expected value Bayes")
    assert "probability.pdf" not in seen["prompt"] and "psychology.pdf" not in seen["prompt"]
    assert "handbook.pdf" in seen["prompt"]                          # general documents are readable by everyone


def test_quiz_with_no_readable_documents_fails_cleanly(mkuser, library, monkeypatch):
    fake_quiz(monkeypatch, MCQ)
    with pytest.raises(ValueError, match="no_material"):
        quizzes.create_quiz(mkuser()["id"], [], "random variables")


def test_grading_stores_attempt_and_weak_topics(library, monkeypatch):
    fake_quiz(monkeypatch, MCQ)
    u = library["admin"]
    q = quizzes.create_quiz(u["id"], courses.allowed_document_ids(u), "random variables", 3, "medium", "mixed")
    res = quizzes.grade(u["id"], q["id"], {1: "B", 2: "B", 3: "A"})       # 1 right, 2 wrong
    assert (res["score"], res["total"], res["pct"]) == (1, 3, 33)
    assert set(res["weak"]) == {"expectation", "bayes"}
    hist = quizzes.attempts(u["id"])
    assert hist[0]["score"] == 1 and hist[0]["quiz_id"] == q["id"]
    review = quizzes.attempt_review(u["id"], res["attempt_id"])
    assert [i["ok"] for i in review["items"]] == [True, False, False] and review["items"][1]["correct"] == "A"


def test_quiz_and_attempts_are_private(mkuser, library, monkeypatch):
    fake_quiz(monkeypatch, MCQ)
    a, b = library["admin"], mkuser()
    q = quizzes.create_quiz(a["id"], courses.allowed_document_ids(a), "random variables")
    res = quizzes.grade(a["id"], q["id"], {1: "B"})
    assert quizzes.load_public(b["id"], q["id"]) is None
    with pytest.raises(ValueError):
        quizzes.grade(b["id"], q["id"], {1: "B"})
    assert quizzes.attempts(b["id"]) == [] and quizzes.attempt_review(b["id"], res["attempt_id"]) is None


@pytest.mark.parametrize("raw,n,expected", [("1B 2D 3A", 3, {1: "B", 2: "D", 3: "A"}), ("1-b, 2:d", 2, {1: "B", 2: "D"}),
                                            ("BDA", 3, {1: "B", 2: "D", 3: "A"}), ("hello", 3, {})])
def test_parse_answers(raw, n, expected):
    assert quizzes.parse_answers(raw, n) == expected


# ---------------------------------------------------------------- planner + progress
def test_plan_tasks_and_completion_tracking(mkuser):
    u = mkuser()
    tasks = study.parse_tasks("2026-12-20 | Read chapter 1\n2026-12-22 | Practice quiz\nReview notes")
    pid = study.add_plan(u["id"], "Final exam", goal="Score above 80%", target_date="2027-01-05", tasks=tasks)
    plan = study.list_plans(u["id"])[0]
    assert (plan["total"], plan["done"], plan["goal"]) == (3, 0, "Score above 80%")
    assert [t["title"] for t in plan["tasks"]][:2] == ["Read chapter 1", "Practice quiz"]   # ordered by date, undated last
    assert study.set_task_done(u["id"], plan["tasks"][0]["id"], True)
    assert study.list_plans(u["id"])[0]["done"] == 1
    study.add_task(u["id"], pid, "Extra revision")
    assert study.list_plans(u["id"])[0]["total"] == 4


def test_planner_is_private(mkuser):
    a, b = mkuser(), mkuser()
    pid = study.add_plan(a["id"], "A plan", tasks=study.parse_tasks("Task one"))
    tid = study.list_plans(a["id"])[0]["tasks"][0]["id"]
    assert study.list_plans(b["id"]) == []
    assert study.set_task_done(b["id"], tid, True) is False
    assert study.delete_task(b["id"], tid) is False and study.delete_plan(b["id"], pid) is False
    with pytest.raises(ValueError):
        study.add_task(b["id"], pid, "intrusion")
    assert study.list_plans(a["id"])[0]["done"] == 0


def test_delete_plan_removes_tasks(mkuser):
    u = mkuser()
    pid = study.add_plan(u["id"], "P", tasks=study.parse_tasks("a\nb"))
    assert study.delete_plan(u["id"], pid)
    assert study.progress_report(u["id"])["tasks_total"] == 0


def test_progress_recommendations_reflect_real_data(mkuser):
    from datetime import date, timedelta
    u = mkuser()
    study.record_quiz(u["id"], "Probability", 1, 5, "bayes,conditional")
    study.add_plan(u["id"], "P", tasks=[{"title": "Overdue task", "due": date.today() - timedelta(days=2)}])
    study.set_topic_status(u["id"], "Random variables", "completed")
    r = study.progress_report(u["id"])
    recs = " ".join(r["recommendations"])
    assert "Probability" in recs and "bayes" in recs and "overdue" in recs.lower()
    assert r["weak_topics"] == ["Probability"] and r["tasks_overdue"][0]["title"] == "Overdue task"


def test_empty_state_recommendation(mkuser):
    assert "Take a short quiz" in " ".join(study.progress_report(mkuser()["id"])["recommendations"])
