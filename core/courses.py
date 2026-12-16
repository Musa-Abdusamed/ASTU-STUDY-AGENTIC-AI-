"""Courses, enrollment and document-level permissions (the single source of truth for access)."""
from sqlalchemy import func, select

from .db import Course, Enrollment, PDFDocument, session_scope


def _is_admin(user: dict) -> bool:
    return user.get("role") == "admin"


# ------------------------------------------------------------------ course CRUD (admin)
def create_course(code: str, name: str, description: str = "") -> int:
    code, name = code.strip().upper(), " ".join(name.split())
    if not (2 <= len(code) <= 30) or not (2 <= len(name) <= 200):
        raise ValueError("Enter a course code (2-30 characters) and a name.")
    with session_scope() as s:
        if s.scalar(select(Course).where(Course.code == code)):
            raise ValueError("A course with this code already exists.")
        c = Course(code=code, name=name, description=description.strip()[:2000])
        s.add(c)
        s.flush()
        return c.id


def update_course(course_id: int, name: str, description: str) -> None:
    with session_scope() as s:
        c = s.get(Course, course_id)
        if not c:
            raise ValueError("Course not found.")
        c.name, c.description = " ".join(name.split()), description.strip()[:2000]


def delete_course(course_id: int) -> None:
    with session_scope() as s:
        for d in s.scalars(select(PDFDocument).where(PDFDocument.course_id == course_id)):
            d.course_id = None  # documents become "general" instead of being deleted
        for e in s.scalars(select(Enrollment).where(Enrollment.course_id == course_id)):
            s.delete(e)
        c = s.get(Course, course_id)
        if c:
            s.delete(c)


def list_courses() -> list[dict]:
    with session_scope() as s:
        counts = dict(s.execute(select(PDFDocument.course_id, func.count(PDFDocument.id))
                                .where(PDFDocument.course_id.is_not(None))
                                .group_by(PDFDocument.course_id)).all())
        rows = s.scalars(select(Course).order_by(Course.code)).all()
        return [{"id": c.id, "code": c.code, "name": c.name, "description": c.description,
                 "documents": counts.get(c.id, 0)} for c in rows]


def course_label(course_id: int | None) -> str:
    if not course_id:
        return "General"
    with session_scope() as s:
        c = s.get(Course, course_id)
        return f"{c.code} - {c.name}" if c else "General"


# ------------------------------------------------------------------ enrollment
def enrolled_ids(user_id: int) -> list[int]:
    with session_scope() as s:
        return list(s.scalars(select(Enrollment.course_id).where(Enrollment.user_id == user_id)))


def enroll(user_id: int, course_id: int) -> None:
    with session_scope() as s:
        if not s.get(Course, course_id):
            raise ValueError("Course not found.")
        if not s.scalar(select(Enrollment).where(Enrollment.user_id == user_id, Enrollment.course_id == course_id)):
            s.add(Enrollment(user_id=user_id, course_id=course_id))


def unenroll(user_id: int, course_id: int) -> None:
    with session_scope() as s:
        for e in s.scalars(select(Enrollment).where(Enrollment.user_id == user_id, Enrollment.course_id == course_id)):
            s.delete(e)


def accessible_courses(user: dict) -> list[dict]:
    """Courses the user may scope a conversation to (admins: all; students: enrolled)."""
    courses = list_courses()
    if _is_admin(user):
        return courses
    mine = set(enrolled_ids(user["id"]))
    return [c for c in courses if c["id"] in mine]


# ------------------------------------------------------------------ document permissions
def allowed_document_ids(user: dict, course_id: int | None = None) -> list[int]:
    """Documents this user may read.
    - Admin: everything (optionally one course).
    - Student: 'general' documents (no course) plus documents of enrolled courses.
      Asking for a course the student is not enrolled in returns nothing."""
    with session_scope() as s:
        q = select(PDFDocument.id).where(PDFDocument.chunks > 0)
        if course_id:
            if not _is_admin(user) and course_id not in enrolled_ids(user["id"]):
                return []
            q = q.where(PDFDocument.course_id == course_id)
        elif not _is_admin(user):
            mine = enrolled_ids(user["id"])
            q = q.where(PDFDocument.course_id.is_(None) | PDFDocument.course_id.in_(mine or [-1]))
        return list(s.scalars(q))


def list_documents_for(user: dict, course_id: int | None = None) -> list[dict]:
    ids = allowed_document_ids(user, course_id)
    if not ids:
        return []
    with session_scope() as s:
        names = {c.id: f"{c.code} - {c.name}" for c in s.scalars(select(Course))}
        rows = s.scalars(select(PDFDocument).where(PDFDocument.id.in_(ids)).order_by(PDFDocument.filename)).all()
        return [{"id": d.id, "filename": d.filename, "pages": d.pages, "chunks": d.chunks,
                 "course_id": d.course_id, "course": names.get(d.course_id, "General"),
                 "created": d.created_at} for d in rows]


def set_document_course(doc_id: int, course_id: int | None) -> None:
    with session_scope() as s:
        d = s.get(PDFDocument, doc_id)
        if not d:
            raise ValueError("Document not found.")
        if course_id and not s.get(Course, course_id):
            raise ValueError("Course not found.")
        d.course_id = course_id or None
