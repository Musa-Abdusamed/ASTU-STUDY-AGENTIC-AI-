import pytest

from core import courses, rag, retrieval
from tests.conftest import make_pdf


def ids(library, *names):
    return [library["docs"][n]["id"] for n in names]


# ---------------------------------------------------------------- course access rules
def test_student_sees_general_plus_enrolled_courses_only(mkuser, library):
    s = mkuser()
    assert set(courses.allowed_document_ids(s)) == set(ids(library, "gen"))            # general only
    courses.enroll(s["id"], library["c_prob"])
    assert set(courses.allowed_document_ids(s)) == set(ids(library, "gen", "prob"))
    courses.unenroll(s["id"], library["c_prob"])
    assert set(courses.allowed_document_ids(s)) == set(ids(library, "gen"))


def test_selecting_an_unenrolled_course_returns_nothing(mkuser, library):
    s = mkuser()
    assert courses.allowed_document_ids(s, library["c_prob"]) == []


def test_admin_sees_everything_and_can_filter(library):
    a = library["admin"]
    assert set(courses.allowed_document_ids(a)) == set(ids(library, "gen", "prob", "psy"))
    assert courses.allowed_document_ids(a, library["c_psy"]) == ids(library, "psy")


def test_enrollment_is_per_student(mkuser, library):
    a, b = mkuser(), mkuser()
    courses.enroll(a["id"], library["c_prob"])
    assert library["docs"]["prob"]["id"] in courses.allowed_document_ids(a)
    assert library["docs"]["prob"]["id"] not in courses.allowed_document_ids(b)


def test_deleting_course_makes_documents_general_not_lost(mkuser, library):
    courses.delete_course(library["c_prob"])
    s = mkuser()
    assert library["docs"]["prob"]["id"] in courses.allowed_document_ids(s)


def test_duplicate_course_code_rejected(library):
    with pytest.raises(ValueError, match="already exists"):
        courses.create_course("stat201", "Duplicate")


# ---------------------------------------------------------------- retrieval correctness
def test_relevant_passage_is_retrieved_with_correct_file_and_page(library):
    hits = retrieval.retrieve("Bayes theorem conditional probability", courses.allowed_document_ids(library["admin"]), k=3)
    top = hits[0]
    assert top["file"] == "probability.pdf" and top["page"] == 2          # page numbers preserved exactly
    assert "Bayes" in top["text"]


def test_multiple_documents_can_contribute(library):
    hits = retrieval.retrieve("scientific study behavior probability", courses.allowed_document_ids(library["admin"]), k=5)
    assert {"probability.pdf", "psychology.pdf"} <= {h["file"] for h in hits}


def test_retrieval_never_leaks_unauthorized_documents(mkuser, library):
    s = mkuser()                                                         # not enrolled anywhere
    hits = retrieval.retrieve("random variable expected value Bayes psychology behavior", courses.allowed_document_ids(s), k=10)
    assert {h["file"] for h in hits} <= {"handbook.pdf"}


def test_course_scope_filters_retrieval(mkuser, library):
    s = mkuser()
    courses.enroll(s["id"], library["c_psy"])
    hits = retrieval.retrieve("random variable behavior", courses.allowed_document_ids(s, library["c_psy"]), k=10)
    assert hits and {h["file"] for h in hits} == {"psychology.pdf"}


def test_no_allowed_documents_returns_empty(library):
    assert retrieval.retrieve("anything", [], k=5) == []


def test_irrelevant_query_is_rejected_by_similarity_floor(library):
    allowed = courses.allowed_document_ids(library["admin"])
    assert retrieval.retrieve("quantum chromodynamics gluon plasma", allowed, k=5, min_score=0.35) == []
    assert retrieval.retrieve("expected value weighted average", allowed, k=5, min_score=0.35)


def test_page_range_fetch_respects_permissions(mkuser, library):
    s = mkuser()
    allowed = courses.allowed_document_ids(s)
    assert retrieval.fetch_pages(allowed, "probability", 1, 2) == []     # not enrolled
    courses.enroll(s["id"], library["c_prob"])
    rows = retrieval.fetch_pages(courses.allowed_document_ids(s), "probability", 2, 2)
    assert [r["page"] for r in rows] == [2] and "Bayes" in rows[0]["text"]


# ---------------------------------------------------------------- ingestion safety
def test_upload_validation(mkuser):
    admin = mkuser("admin")
    with pytest.raises(ValueError, match="not a valid PDF"):
        rag.ingest_pdf(b"MZ not a pdf at all", "evil.pdf", admin["id"])
    with pytest.raises(ValueError, match="not a valid PDF"):
        rag.ingest_pdf(b"<html>hi</html>", "page.pdf", admin["id"])
    with pytest.raises(ValueError, match="larger than"):
        rag.validate_pdf_upload(b"%PDF-" + b"0" * (51 * 1024 * 1024), "big.pdf")
    with pytest.raises(ValueError, match="Only .pdf"):
        rag.validate_pdf_upload(make_pdf(["x"]), "notes.txt")


def test_duplicate_upload_rejected(mkuser):
    admin = mkuser("admin")
    data = make_pdf(["unique content about thermodynamics entropy"])
    rag.ingest_pdf(data, "a.pdf", admin["id"])
    with pytest.raises(ValueError, match="already been uploaded"):
        rag.ingest_pdf(data, "b.pdf", admin["id"])


# ---------------------------------------------------------------- regression: vectors must follow their document
def _chunk_count(doc_id):
    from sqlalchemy import text
    from core import db
    with db.get_engine().connect() as c:
        return c.execute(text("select count(*) from public.data_test_chunks where metadata_->>'astu_doc_id' = :d"),
                         {"d": str(doc_id)}).scalar()


def test_deleting_a_document_removes_its_vectors(library):
    doc = library["docs"]["prob"]["id"]
    assert _chunk_count(doc) > 0
    rag.delete_document(doc)
    assert _chunk_count(doc) == 0
    assert retrieval.retrieve("Bayes theorem", [doc], k=5) == []


def test_backfill_repairs_legacy_chunks(library):
    """Chunks ingested before 'astu_doc_id' existed are matched back to their document by file name."""
    from sqlalchemy import text
    from core import db
    doc = library["docs"]["psy"]["id"]
    with db.get_engine().begin() as c:                       # simulate a legacy chunk
        c.execute(text("update public.data_test_chunks set metadata_ = (metadata_::jsonb - 'astu_doc_id')::json "
                       "where metadata_->>'astu_doc_id' = :d"), {"d": str(doc)})
    assert retrieval.retrieve("scientific study behavior", [doc], k=3) == []
    assert rag.backfill_chunk_doc_ids() >= 1
    assert retrieval.retrieve("scientific study behavior", [doc], k=3)[0]["file"] == "psychology.pdf"
    assert rag.backfill_chunk_doc_ids() == 0                 # idempotent
