"""Upgrade safety: a database created by the PREVIOUS version of the app must migrate in place without data loss."""
import json

import pytest
from sqlalchemy import inspect, text

from core import auth, chats, db, rag, study

OLD_SCHEMA = """
CREATE TABLE users (id SERIAL PRIMARY KEY, email VARCHAR(255) UNIQUE NOT NULL, name VARCHAR(120) NOT NULL,
  password_hash VARCHAR(255) NOT NULL, role VARCHAR(10), created_at TIMESTAMPTZ);
CREATE TABLE chats (id SERIAL PRIMARY KEY, user_id INT REFERENCES users(id) ON DELETE CASCADE, title VARCHAR(200),
  created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ);
CREATE TABLE messages (id SERIAL PRIMARY KEY, chat_id INT REFERENCES chats(id) ON DELETE CASCADE, role VARCHAR(10),
  content TEXT, sources TEXT, created_at TIMESTAMPTZ);
CREATE TABLE documents (id SERIAL PRIMARY KEY, filename VARCHAR(300), file_hash VARCHAR(64) UNIQUE, pages INT, chunks INT,
  uploaded_by INT REFERENCES users(id) ON DELETE SET NULL, created_at TIMESTAMPTZ);
CREATE TABLE study_plans (id SERIAL PRIMARY KEY, user_id INT REFERENCES users(id) ON DELETE CASCADE, title VARCHAR(200),
  content TEXT, target_date VARCHAR(40), created_at TIMESTAMPTZ);
CREATE TABLE quiz_results (id SERIAL PRIMARY KEY, user_id INT REFERENCES users(id) ON DELETE CASCADE, topic VARCHAR(200),
  score INT, total INT, weak_areas TEXT, created_at TIMESTAMPTZ);
CREATE TABLE quizzes (id SERIAL PRIMARY KEY, user_id INT REFERENCES users(id) ON DELETE CASCADE, topic VARCHAR(200),
  payload TEXT, created_at TIMESTAMPTZ);
"""


@pytest.fixture
def legacy_db():
    engine = db.get_engine()
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public; CREATE EXTENSION vector;"))
        c.execute(text(OLD_SCHEMA))
        c.execute(text("INSERT INTO users (id,email,name,password_hash,role,created_at) VALUES "
                       "(1,'old@astu.edu.et','Old Student','$2b$12$x','user',now())"))
        c.execute(text("INSERT INTO chats (id,user_id,title,created_at,updated_at) VALUES (1,1,'old chat',now(),now())"))
        c.execute(text("INSERT INTO messages (chat_id,role,content,sources,created_at) VALUES "
                       "(1,'user','hello',NULL,now()), "
                       "(1,'assistant','answer','[{\"file\": \"book.pdf\", \"page\": 8, \"snippet\": \"s\"}]',now())"))
        c.execute(text("INSERT INTO documents (id,filename,file_hash,pages,chunks,created_at) VALUES (1,'book.pdf','h1',10,25,now())"))
        c.execute(text("INSERT INTO study_plans (user_id,title,content,created_at) VALUES (1,'Old plan','- read',now())"))
        c.execute(text("INSERT INTO quiz_results (user_id,topic,score,total,weak_areas,created_at) VALUES (1,'Prob',2,5,'bayes',now())"))
    yield
    with engine.begin() as c:                      # restore the normal test schema for the remaining tests
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public; CREATE EXTENSION vector;"))
    db.init_db()
    rag.get_vector_store.clear()                    # the cached store still thinks its table exists
    rag.ensure_vector_table()


def test_old_database_migrates_in_place_without_data_loss(legacy_db):
    applied = db.init_db()
    assert {"users.avatar", "chats.course_id", "chats.mode", "messages.feedback", "documents.course_id",
            "study_plans.goal", "quiz_results.answers", "quizzes.difficulty", "quizzes.kind",
            "quizzes.time_limit_min", "quizzes.started_at", "quiz_results.kind"} <= set(applied)
    insp = inspect(db.get_engine())
    assert {"courses", "enrollments", "study_tasks", "password_resets", "flashcards", "document_files"} <= set(insp.get_table_names())
    assert db.init_db() == []                                  # idempotent: second start changes nothing

    # the old user can still sign in data-wise, and old rows are intact
    with db.session_scope() as s:
        u = s.get(db.User, 1)
        assert (u.email, u.avatar) == ("old@astu.edu.et", None)
        assert s.get(db.PDFDocument, 1).course_id is None      # old documents stay available as "general"
    chat = chats.get_chat(1, 1)
    assert chat["mode"] == "auto" and [m["role"] for m in chat["messages"]] == ["user", "assistant"]
    assert chat["messages"][1]["sources"][0]["page"] == 8      # old list-style citation payload still renders
    plan = study.list_plans(1)[0]
    assert plan["title"] == "Old plan" and plan["tasks"] == [] and plan["content"] == "- read"
    from core import quizzes
    old = quizzes.attempts(1)[0]
    assert old["kind"] == "quiz" and quizzes.attempt_review(1, old["id"]) is None   # Phase 1 attempt without a stored quiz: handled
    r = study.progress_report(1)
    assert r["quizzes"][0]["pct"] == 40 and r["weak_areas"] == [("bayes", 1)]


def test_new_features_work_on_the_migrated_database(legacy_db):
    from core import accounts, courses
    db.init_db()
    cid = courses.create_course("MATH101", "Calculus")
    with db.session_scope() as s:                              # sqlalchemy models read/write the ALTERed columns
        s.get(db.PDFDocument, 1).course_id = cid
    assert courses.list_courses()[0]["documents"] == 1
    import io
    from PIL import Image
    buf = io.BytesIO(); Image.new("RGB", (50, 50), (1, 2, 3)).save(buf, "PNG")
    accounts.set_avatar(1, buf.getvalue())
    assert accounts.get_avatar(1) is not None
    study.add_plan(1, "New plan", tasks=study.parse_tasks("a\nb"))
    assert sorted(p["title"] for p in study.list_plans(1)) == ["New plan", "Old plan"]
