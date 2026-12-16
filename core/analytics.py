"""Administrator analytics. Every function re-checks the caller is an admin."""
import json
import re
from collections import Counter
from datetime import timedelta

from sqlalchemy import func, select

from . import courses, retrieval
from .db import Chat, Message, User, session_scope, utcnow

GAP = re.compile(r"couldn'?t find|could not find|not (?:found )?in the (?:selected )?course materials", re.I)


def _admin(admin_id: int) -> None:
    with session_scope() as s:
        u = s.get(User, admin_id)
        if not u or u.role != "admin":
            raise PermissionError("Administrators only.")


def overview(admin_id: int, days: int = 14) -> dict:
    _admin(admin_id)
    since = utcnow() - timedelta(days=days)
    with session_scope() as s:
        per_day = s.execute(select(func.date(Message.created_at), func.count(Message.id))
                            .where(Message.role == "user", Message.created_at >= since)
                            .group_by(func.date(Message.created_at)).order_by(func.date(Message.created_at))).all()
        active = s.scalar(select(func.count(func.distinct(Chat.user_id))).join(Message, Message.chat_id == Chat.id)
                          .where(Message.role == "user", Message.created_at >= utcnow() - timedelta(days=7))) or 0
        fb = dict(s.execute(select(Message.feedback, func.count(Message.id)).where(Message.feedback.is_not(None))
                            .group_by(Message.feedback)).all())
        modes = dict(s.execute(select(Chat.mode, func.count(Chat.id)).group_by(Chat.mode)).all())
        return {"users": s.scalar(select(func.count(User.id))) or 0, "chats": s.scalar(select(func.count(Chat.id))) or 0,
                "questions": s.scalar(select(func.count(Message.id)).where(Message.role == "user")) or 0,
                "active_7d": active, "per_day": [(str(d), n) for d, n in per_day],
                "helpful": fb.get(1, 0), "not_helpful": fb.get(-1, 0), "modes": modes}


def feedback_per_day(admin_id: int, days: int = 14) -> list[dict]:
    """[{'day','likes','dislikes'}] for the last N days."""
    _admin(admin_id)
    since = utcnow() - timedelta(days=days)
    with session_scope() as s:
        rows = s.execute(select(func.date(Message.created_at), Message.feedback, func.count(Message.id))
                         .where(Message.feedback.is_not(None), Message.created_at >= since)
                         .group_by(func.date(Message.created_at), Message.feedback)
                         .order_by(func.date(Message.created_at))).all()
    days_map: dict[str, dict] = {}
    for d, f, n in rows:
        row = days_map.setdefault(str(d), {"day": str(d), "likes": 0, "dislikes": 0})
        row["likes" if f == 1 else "dislikes"] += n
    return list(days_map.values())


def feedback_rows(admin_id: int, rating: int | None = None, limit: int = 300) -> list[dict]:
    """Rated answers with the question that led to them. rating: 1 liked, -1 disliked, None both."""
    _admin(admin_id)
    out = []
    with session_scope() as s:
        q = select(Message).where(Message.feedback.is_not(None))
        if rating in (1, -1):
            q = q.where(Message.feedback == rating)
        for m in s.scalars(q.order_by(Message.id.desc()).limit(limit)):
            prev = s.scalars(select(Message).where(Message.chat_id == m.chat_id, Message.id < m.id, Message.role == "user")
                             .order_by(Message.id.desc()).limit(1)).first()
            chat = s.get(Chat, m.chat_id)
            out.append({"rating": m.feedback, "question": (prev.content if prev else "")[:300],
                        "answer": (m.content or "")[:400], "mode": chat.mode if chat else "", "when": m.created_at})
    return out


def tool_usage(admin_id: int, sample: int = 2000) -> list[tuple[str, int]]:
    _admin(admin_id)
    with session_scope() as s:
        raws = s.scalars(select(Message.sources).where(Message.role == "assistant", Message.sources.is_not(None))
                         .order_by(Message.id.desc()).limit(sample)).all()
    c = Counter()
    for r in raws:
        try:
            data = json.loads(r)
            c.update(data.get("tools", []) if isinstance(data, dict) else [])
        except ValueError:
            pass
    return c.most_common(15)


def knowledge_gaps(admin_id: int, limit: int = 30) -> list[dict]:
    """Questions the assistant could not answer from course materials: what to upload next."""
    _admin(admin_id)
    out = []
    with session_scope() as s:
        rows = s.scalars(select(Message).where(Message.role == "assistant").order_by(Message.id.desc()).limit(1500)).all()
        for m in rows:
            if GAP.search(m.content or ""):
                prev = s.scalars(select(Message).where(Message.chat_id == m.chat_id, Message.id < m.id, Message.role == "user")
                                 .order_by(Message.id.desc()).limit(1)).first()
                if prev:
                    out.append({"question": prev.content[:300], "when": m.created_at})
            if len(out) >= limit:
                break
    return out


def test_retrieval(admin_id: int, query: str, course_id: int | None = None, k: int = 8) -> list[dict]:
    """Show what retrieval returns (with raw similarity scores) so RETRIEVAL_MIN_SCORE can be tuned on real documents."""
    _admin(admin_id)
    with session_scope() as s:
        admin = {"id": admin_id, "role": "admin"}
    return retrieval.retrieve(query, courses.allowed_document_ids(admin, course_id), k=k, min_score=0.0)
