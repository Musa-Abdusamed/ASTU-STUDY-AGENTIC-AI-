"""Timed mock exams. Built on the quiz engine; the deadline is enforced on the server."""
import json
from datetime import timedelta

from . import quizzes, study
from .db import Quiz, session_scope, utcnow

GRACE_SECONDS = 60


def create_exam(user_id: int, doc_ids: list[int], topics: list[str], n: int = 10, minutes: int = 30,
                difficulty: str = "medium", course_id: int | None = None) -> dict:
    topics = [t.strip() for t in topics if t.strip()][:8]
    if not topics:
        raise ValueError("Add at least one topic or chapter.")
    n, minutes = max(3, min(int(n), 30)), max(5, min(int(minutes), 180))
    context = quizzes.build_context(doc_ids, topics, per_topic=5)
    if not context:
        raise ValueError("no_material")
    label = ", ".join(topics)
    questions = quizzes.generate_questions(context, label, n, difficulty if difficulty in quizzes.DIFFICULTIES else "medium", "all")
    if not questions:
        raise ValueError("generation_failed")
    qid = study.save_quiz(user_id, f"Exam: {label}"[:200], json.dumps({"questions": questions}, ensure_ascii=False),
                          course_id=course_id, difficulty=difficulty, kind="exam", time_limit_min=minutes)
    return {"id": qid, "topic": label, "minutes": minutes, "n": len(questions),
            "points": sum(q["points"] for q in questions)}


def start_exam(user_id: int, quiz_id: int) -> dict:
    """Start the clock (once). Returns the public questions and the deadline."""
    with session_scope() as s:
        q = s.get(Quiz, quiz_id)
        if not q or q.user_id != user_id or q.kind != "exam":
            raise ValueError("Exam not found.")
        if q.started_at is None:
            q.started_at = utcnow()
        deadline = q.started_at + timedelta(minutes=q.time_limit_min or 30)
        questions = json.loads(q.payload)["questions"]
        return {"id": q.id, "topic": q.topic, "deadline": deadline, "started_at": q.started_at,
                "questions": quizzes.public_questions(questions)}


def submit_exam(user_id: int, quiz_id: int, answers: dict[int, str]) -> dict:
    with session_scope() as s:
        q = s.get(Quiz, quiz_id)
        if not q or q.user_id != user_id or q.kind != "exam":
            raise ValueError("Exam not found.")
        if q.started_at is None:
            raise ValueError("The exam has not been started.")
        elapsed = (utcnow() - q.started_at).total_seconds()
        limit = (q.time_limit_min or 30) * 60
    res = quizzes.grade(user_id, quiz_id, answers, kind="exam")
    res.update(elapsed_s=int(elapsed), limit_s=limit, late=elapsed > limit + GRACE_SECONDS)
    return res
