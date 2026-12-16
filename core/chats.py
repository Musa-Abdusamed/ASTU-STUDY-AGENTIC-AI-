"""Conversation persistence. Every function takes the signed-in user's id and enforces ownership."""
import json
from datetime import datetime, timezone

from sqlalchemy import func, select

from .db import Chat, Message, session_scope


def _payload(raw: str | None) -> dict:
    base = {"sources": [], "web": [], "exports": [], "steps": [], "tools": []}
    if not raw:
        return base
    data = json.loads(raw)
    if isinstance(data, list):  # oldest format: just a list of document sources
        base["sources"] = data
    elif isinstance(data, dict):
        base.update({k: data.get(k, base[k]) for k in base})
    return base


def create_chat(user_id: int, title: str, course_id: int | None = None, mode: str = "auto") -> int:
    with session_scope() as s:
        chat = Chat(user_id=user_id, title=" ".join(title.split())[:60] or "New chat",
                    course_id=course_id or None, mode=mode if mode in ("auto", "course", "web") else "auto")
        s.add(chat)
        s.flush()
        return chat.id


def list_chats(user_id: int, limit: int = 30) -> list[dict]:
    with session_scope() as s:
        rows = s.scalars(select(Chat).where(Chat.user_id == user_id)
                         .order_by(Chat.updated_at.desc()).limit(limit)).all()
        return [{"id": c.id, "title": c.title, "mode": c.mode, "course_id": c.course_id} for c in rows]


def get_chat(user_id: int, chat_id: int) -> dict | None:
    with session_scope() as s:
        chat = s.get(Chat, chat_id)
        if not chat or chat.user_id != user_id:
            return None
        return {"id": chat.id, "title": chat.title, "mode": chat.mode, "course_id": chat.course_id,
                "messages": [{"id": m.id, "role": m.role, "content": m.content, "created": m.created_at,
                              "feedback": m.feedback, **_payload(m.sources)} for m in chat.messages]}


def add_message(user_id: int, chat_id: int, role: str, content: str, payload: dict | None = None) -> int:
    with session_scope() as s:
        chat = s.get(Chat, chat_id)
        if not chat or chat.user_id != user_id:
            raise PermissionError("Conversation not found.")
        msg = Message(chat_id=chat_id, role=role, content=content,
                      sources=json.dumps(payload, ensure_ascii=False, default=str) if payload else None)
        s.add(msg)
        chat.updated_at = datetime.now(timezone.utc)
        s.flush()
        return msg.id


def update_scope(user_id: int, chat_id: int, mode: str, course_id: int | None) -> None:
    with session_scope() as s:
        chat = s.get(Chat, chat_id)
        if chat and chat.user_id == user_id:
            chat.mode, chat.course_id = (mode if mode in ("auto", "course", "web") else "auto"), course_id or None


def delete_chat(user_id: int, chat_id: int) -> bool:
    with session_scope() as s:
        chat = s.get(Chat, chat_id)
        if chat and chat.user_id == user_id:
            s.delete(chat)
            return True
    return False


def set_feedback(user_id: int, message_id: int, value: int | None) -> bool:
    """value: 1 helpful, -1 not helpful, None clears. Only assistant messages in the user's own chats."""
    with session_scope() as s:
        msg = s.get(Message, message_id)
        if not msg or msg.role != "assistant" or s.get(Chat, msg.chat_id).user_id != user_id:
            return False
        msg.feedback = value if value in (1, -1) else None
        return True


def drop_last_assistant(user_id: int, chat_id: int) -> bool:
    """Remove the final assistant reply so it can be regenerated."""
    with session_scope() as s:
        chat = s.get(Chat, chat_id)
        if not chat or chat.user_id != user_id or not chat.messages or chat.messages[-1].role != "assistant":
            return False
        s.delete(chat.messages[-1])
        return True


def messages_today(user_id: int) -> int:
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    with session_scope() as s:
        return s.scalar(select(func.count(Message.id)).join(Chat).where(
            Chat.user_id == user_id, Message.role == "user", Message.created_at >= start)) or 0
