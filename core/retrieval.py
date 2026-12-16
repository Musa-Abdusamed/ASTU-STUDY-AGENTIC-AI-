"""Permission-scoped semantic retrieval over the pgvector table (plain SQL, no metadata-filter API).

Every query is restricted to an explicit list of document ids supplied by core.courses.allowed_document_ids(),
so a student can never retrieve passages from a document they are not allowed to read."""
from llama_index.core.settings import Settings
from sqlalchemy import text

from . import config, rag
from .db import get_engine


def _table() -> str:
    return f'public."data_{config.VECTOR_TABLE}"'


def _vec(v: list[float]) -> str:
    return "[" + ",".join(f"{x:.7f}" for x in v) + "]"


def retrieve(query: str, doc_ids: list[int], k: int = 5, min_score: float | None = None) -> list[dict]:
    """Top-k passages (cosine similarity) restricted to doc_ids. Returns [] when nothing is allowed."""
    if not doc_ids or not query.strip():
        return []
    rag.init_models()
    rag.ensure_vector_table()
    floor = config.RETRIEVAL_MIN_SCORE if min_score is None else min_score
    emb = Settings.embed_model.get_query_embedding(query)
    sql = text(f"""
        SELECT text, metadata_->>'file_name' AS file, metadata_->>'page' AS page,
               metadata_->>'astu_doc_id' AS document_id,
               1 - (embedding <=> CAST(:q AS vector)) AS score
        FROM {_table()}
        WHERE metadata_->>'astu_doc_id' = ANY(:ids)
        ORDER BY embedding <=> CAST(:q AS vector)
        LIMIT :k""")
    with get_engine().connect() as conn:
        rows = conn.execute(sql, {"q": _vec(emb), "ids": [str(i) for i in doc_ids], "k": int(k)}).all()
    return [{"text": r.text, "file": r.file, "page": int(r.page) if r.page and r.page.isdigit() else r.page,
             "document_id": int(r.document_id), "score": round(float(r.score), 4)}
            for r in rows if r.score >= floor]


def fetch_pages(doc_ids: list[int], document_name: str, start: int, end: int, max_chars: int = 30000) -> list[dict]:
    """Passages of one document between two pages (inclusive), restricted to doc_ids."""
    if not doc_ids:
        return []
    rag.ensure_vector_table()
    sql = text(f"""
        SELECT text, metadata_->>'file_name' AS file, metadata_->>'page' AS page,
               metadata_->>'astu_doc_id' AS document_id
        FROM {_table()}
        WHERE metadata_->>'astu_doc_id' = ANY(:ids)
          AND metadata_->>'file_name' ILIKE :f
          AND CAST(metadata_->>'page' AS INTEGER) BETWEEN :a AND :b
        ORDER BY CAST(metadata_->>'page' AS INTEGER), id""")
    with get_engine().connect() as conn:
        rows = conn.execute(sql, {"ids": [str(i) for i in doc_ids], "f": f"%{document_name}%",
                                  "a": int(start), "b": int(end)}).all()
    out, size = [], 0
    for r in rows:
        size += len(r.text)
        if size > max_chars:
            break
        out.append({"text": r.text, "file": r.file, "page": int(r.page), "document_id": int(r.document_id)})
    return out
