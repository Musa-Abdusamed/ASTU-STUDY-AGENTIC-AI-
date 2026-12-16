"""Test harness. Runs against a REAL PostgreSQL + pgvector database (never your production one).

    TEST_DATABASE_URL=postgresql://user:pass@host:5432/astu_test pytest -q

The database name must contain 'test' because the suite drops and recreates tables."""
import hashlib
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

TEST_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://astu:astu@127.0.0.1:5432/astu_test")
if "test" not in TEST_URL.rsplit("/", 1)[-1]:
    raise SystemExit("Refusing to run: TEST_DATABASE_URL must point to a database whose name contains 'test'.")
os.environ.update({"DATABASE_URL": TEST_URL, "EMBED_DIM": "256", "VECTOR_TABLE": "test_chunks",
                   "GOOGLE_API_KEY": "test-key", "ADMIN_EMAIL": "", "ADMIN_PASSWORD": "",
                   "LANGSMITH_TRACING": "false"})

import pytest  # noqa: E402
from llama_index.core.base.embeddings.base import BaseEmbedding  # noqa: E402
from llama_index.core.settings import Settings  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402
from sqlalchemy import text  # noqa: E402

DIM = 256


class HashEmbedding(BaseEmbedding):
    """Deterministic bag-of-words embedding so similarity is meaningful without any API."""

    def _vec(self, t: str) -> list[float]:
        v = [0.0] * DIM
        for w in re.findall(r"[a-z]{3,}", t.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % DIM] += 1.0
        n = sum(x * x for x in v) ** 0.5 or 1.0
        return [x / n for x in v]

    def _get_query_embedding(self, query): return self._vec(query)
    def _get_text_embedding(self, text): return self._vec(text)
    async def _aget_query_embedding(self, query): return self._vec(query)


def make_pdf(pages: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for body in pages:
        y = 800
        for line in body.split("\n"):
            c.drawString(50, y, line)
            y -= 16
        c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture(scope="session", autouse=True)
def _db():
    from core import db, rag
    try:
        engine = db.get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as e:  # pragma: no cover
        pytest.skip(f"Test database not reachable: {e}", allow_module_level=True)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public; CREATE EXTENSION IF NOT EXISTS vector;"))
    Settings.embed_model = HashEmbedding()
    rag.init_models = lambda: True            # no real model calls in tests
    db.init_db()
    rag.ensure_vector_table()
    yield


@pytest.fixture(autouse=True)
def clean(_db):
    from core import db
    with db.get_engine().begin() as conn:
        tables = [t.name for t in db.Base.metadata.sorted_tables] + ["data_test_chunks"]
        conn.execute(text("TRUNCATE " + ", ".join(f'public."{t}"' for t in tables) + " RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture
def mkuser():
    from core import auth, db
    n = {"i": 0}

    def _make(role="user", name=None):
        n["i"] += 1
        u = auth.register_user(name or f"User {n['i']}", f"user{n['i']}@astu.edu.et", "password123")
        if role == "admin":
            with db.session_scope() as s:
                s.get(db.User, u["id"]).role = "admin"
            u["role"] = "admin"
        return u
    return _make


@pytest.fixture
def library(mkuser):
    """Two courses with one document each + one general document, ingested through the real pipeline."""
    from core import courses, rag
    admin = mkuser("admin", "Admin")
    c_prob = courses.create_course("STAT201", "Probability and Statistics")
    c_psy = courses.create_course("PSYC101", "Introduction to Psychology")
    docs = {
        "prob": rag.ingest_pdf(make_pdf(["A random variable maps outcomes of an experiment to numbers.\nThe expected value is the weighted average.",
                                         "Bayes theorem relates conditional probability and prior probability."]),
                               "probability.pdf", admin["id"], c_prob),
        "psy": rag.ingest_pdf(make_pdf(["Psychology is the scientific study of behavior and mental processes.\nBehavior includes observable actions."]),
                              "psychology.pdf", admin["id"], c_psy),
        "gen": rag.ingest_pdf(make_pdf(["The ASTU library opens at eight in the morning and closes at six in the evening."]),
                              "handbook.pdf", admin["id"], None),
    }
    return {"admin": admin, "c_prob": c_prob, "c_psy": c_psy, "docs": docs}


# ---------------------------------------------------------------- scripted function-calling model
from llama_index.core.llms import ChatMessage, ChatResponse, LLMMetadata, MockLLM  # noqa: E402
from llama_index.core.llms.llm import ToolSelection  # noqa: E402


class ScriptedLLM(MockLLM):
    """A fake tool-calling model that follows a script: ('tool', name, kwargs) or ('text', answer)."""
    script: list = []
    log: list = []
    delay: float = 0.0

    @property
    def metadata(self):
        return LLMMetadata(is_function_calling_model=True, context_window=8000, num_output=256)

    def get_tool_calls_from_response(self, response, error_on_no_tool_call=True, **kw):
        tc = response.additional_kwargs.get("tool")
        return [ToolSelection(tool_id=f"t{len(self.log)}", tool_name=tc, tool_kwargs=response.additional_kwargs["kw"])] if tc else []

    async def astream_chat_with_tools(self, tools, user_msg=None, chat_history=None, **kw):
        import asyncio
        if self.delay:
            await asyncio.sleep(self.delay)
        self.log.append({"tools": [t.metadata.name for t in tools], "last": str(chat_history[-1].content),
                         "system": str(chat_history[0].content) if chat_history else ""})
        step = self.script.pop(0) if self.script else ("text", "(script finished)")

        async def gen():
            if step[0] == "tool":
                yield ChatResponse(message=ChatMessage(role="assistant", content=""), additional_kwargs={"tool": step[1], "kw": step[2]})
            else:
                yield ChatResponse(message=ChatMessage(role="assistant", content=step[1]), delta=step[1])
        return gen()


@pytest.fixture
def llm():
    def _make(script, delay=0.0):
        m = ScriptedLLM()
        m.script, m.log, m.delay = list(script), [], delay
        Settings.llm = m
        return m
    return _make
