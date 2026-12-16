"""Open the cited page of an original PDF (permission-checked)."""
import io

import pypdfium2 as pdfium

from . import courses
from .db import DocumentFile, PDFDocument, session_scope


def has_original(doc_id: int) -> bool:
    with session_scope() as s:
        return s.get(DocumentFile, doc_id) is not None


def _bytes(user: dict, doc_id: int) -> tuple[str, bytes] | None:
    if doc_id not in courses.allowed_document_ids(user):
        raise PermissionError("You do not have access to this document.")
    with session_scope() as s:
        f, d = s.get(DocumentFile, doc_id), s.get(PDFDocument, doc_id)
        return (d.filename, bytes(f.data)) if f and d else None


def original(user: dict, doc_id: int) -> tuple[str, bytes] | None:
    return _bytes(user, doc_id)


def render_page(user: dict, doc_id: int, page: int, scale: float = 1.6) -> bytes | None:
    """PNG of page `page` (1-based) or None when the original was not stored."""
    got = _bytes(user, doc_id)
    if not got:
        return None
    pdf = pdfium.PdfDocument(got[1])
    if not (1 <= int(page) <= len(pdf)):
        raise ValueError("Page out of range.")
    out = io.BytesIO()
    pdf[int(page) - 1].render(scale=scale).to_pil().save(out, format="PNG")
    return out.getvalue()
