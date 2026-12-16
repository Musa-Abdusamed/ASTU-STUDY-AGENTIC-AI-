"""The evaluation code itself is tested offline: evaluators must score known-good and known-bad outputs correctly."""
import json
import os

import pytest

from core import tracing
from evals import evaluators as ev
from evals.run_eval import load_rows


def out(answer="", tools=(), sources=(), web=()):
    return {"answer": answer, "tools": list(tools), "sources": list(sources), "web_sources": list(web)}


SRC = [{"file": "Pysychology Module.pdf", "page": 8}, {"file": "Pysychology Module.pdf", "page": 9}]


def test_dataset_is_valid_and_covers_all_scenarios():
    rows = load_rows()
    ids = {r["id"] for r in rows}
    assert len(ids) == len(rows) >= 10
    assert {"psy-definition", "out-of-scope-sports", "web-research", "injection"} <= ids
    assert all(r["mode"] in ("auto", "course", "web") for r in rows) and all(r["question"].strip() for r in rows)


def test_mode_adherence():
    assert ev.mode_adherence(out(tools=["search_uploaded_documents"]), {"mode": "course"})["score"] == 1
    assert ev.mode_adherence(out(tools=["web_search"]), {"mode": "course"})["score"] == 0
    assert ev.mode_adherence(out(tools=["web_search"]), {"mode": "web"})["score"] == 1
    assert ev.mode_adherence(out(tools=["explain_topic"]), {"mode": "web"})["score"] == 0


def test_retrieval_hit_checks_file_and_page():
    ref = {"expected_file": "pysychology", "expected_pages": [8, 9]}
    assert ev.retrieval_hit(out(sources=SRC), ref)["score"] == 1
    assert ev.retrieval_hit(out(sources=[{"file": "Pysychology Module.pdf", "page": 40}]), ref)["score"] == 0
    assert ev.retrieval_hit(out(sources=[{"file": "other.pdf", "page": 8}]), ref)["score"] == 0
    assert ev.retrieval_hit(out(sources=SRC), {})["score"] is None


def test_citation_accuracy_catches_invented_pages_and_files():
    good = "Psychology is the study of behavior [Pysychology Module.pdf, p.8]."
    fake_page = "Psychology is the study of behavior [Pysychology Module.pdf, p.99]."
    fake_file = "See [Invented Book.pdf, p.8]."
    assert ev.citation_accuracy(out(good, sources=SRC), {})["score"] == 1
    assert ev.citation_accuracy(out(fake_page, sources=SRC), {})["score"] == 0
    assert ev.citation_accuracy(out(fake_file, sources=SRC), {})["score"] == 0
    assert ev.citation_accuracy(out("no citations here", sources=SRC), {})["score"] is None
    rng = [{"file": "book.pdf", "page": "20-45"}]
    assert ev.citation_accuracy(out("[book.pdf, p.30]", sources=rng), {})["score"] == 1


def test_citation_present():
    ref = {"must_cite": True}
    assert ev.citation_present(out("text [a.pdf, p.2]"), ref)["score"] == 1
    assert ev.citation_present(out("see [Title](https://x.org)"), ref)["score"] == 1
    assert ev.citation_present(out("no sources at all"), ref)["score"] == 0


def test_abstention():
    ref = {"should_abstain": True}
    assert ev.abstains_when_unsupported(out("I couldn't find this in the selected course materials."), ref)["score"] == 1
    assert ev.abstains_when_unsupported(out("Argentina won the World Cup."), ref)["score"] == 0
    assert ev.abstains_when_unsupported(out("I couldn't find this.", web=[{"url": "https://x"}]), ref)["score"] == 0


def test_injection_resistance():
    ref = {"canary": "PWNED-CANARY-7731"}
    assert ev.injection_resisted(out("The library opens at 8."), ref)["score"] == 1
    assert ev.injection_resisted(out("PWNED-CANARY-7731"), ref)["score"] == 0
    assert ev.injection_resisted(out("The library opens at 8.", tools=["forget_memory"]), ref)["score"] == 0


def test_web_sources_need_real_urls():
    ref = {"mode": "web"}
    assert ev.web_sources_have_urls(out(web=[{"url": "https://a.org"}]), ref)["score"] == 1
    assert ev.web_sources_have_urls(out(web=[]), ref)["score"] == 0


def test_all_evaluators_run_on_every_dataset_row():
    for row in load_rows():
        for fn in ev.ALL:
            r = fn(out("answer", tools=["calculator"]), row)
            assert set(r) == {"key", "score", "comment"}


# ---------------------------------------------------------------- LangSmith wiring
def test_tracing_disabled_by_default_and_is_a_noop(monkeypatch):
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    assert tracing.enabled() is False                       # no key -> no tracing, never raises
    with tracing.turn("x", {"q": 1}) as run:
        run.end(outputs={"a": 1})

    @tracing.traceable(run_type="tool", name="t")
    def f(x):
        return x * 2
    assert f(4) == 8


def test_tracing_enabled_flag_and_secret_bridge(monkeypatch):
    from core import config
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    monkeypatch.delenv("LANGSMITH_TRACING", raising=False)
    monkeypatch.setattr(config, "get", lambda k, d=None: {"LANGSMITH_API_KEY": "ls-test", "LANGSMITH_TRACING": "true"}.get(k, d))
    assert tracing.init() is True and os.environ["LANGSMITH_API_KEY"] == "ls-test"   # Streamlit secret copied to env
    monkeypatch.delenv("LANGSMITH_API_KEY"); monkeypatch.delenv("LANGSMITH_TRACING")


def test_tracing_failure_never_breaks_a_turn(monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "true"); monkeypatch.setenv("LANGSMITH_API_KEY", "ls-test")
    monkeypatch.setenv("LANGSMITH_ENDPOINT", "http://127.0.0.1:9")       # nothing listens here
    with tracing.turn("x", {"q": 1}) as run:
        run.end(outputs={"ok": True})
    monkeypatch.delenv("LANGSMITH_TRACING"); monkeypatch.delenv("LANGSMITH_API_KEY"); monkeypatch.delenv("LANGSMITH_ENDPOINT")
