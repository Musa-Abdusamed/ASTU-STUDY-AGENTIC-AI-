"""Run the evaluation suite.

    # with LangSmith (traces + experiment comparison in the web UI)
    LANGSMITH_API_KEY=... LANGSMITH_TRACING=true python -m evals.run_eval --user you@astu.edu.et

    # without LangSmith: same evaluators, results printed locally
    python -m evals.run_eval --user you@astu.edu.et --offline

Needs the app's normal settings (DATABASE_URL, GOOGLE_API_KEY, ...). The user's account decides which course
materials are visible, so use an account enrolled in the TEST course(s) your dataset refers to."""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from evals.evaluators import ALL  # noqa: E402

DATASET = os.path.join(os.path.dirname(__file__), "dataset.jsonl")


def load_rows() -> list[dict]:
    with open(DATASET, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def make_target(user_email: str):
    from sqlalchemy import select
    from core import agent, db, tracing
    tracing.init()
    with db.session_scope() as s:
        u = s.scalar(select(db.User).where(db.User.email == user_email.lower()))
        if not u:
            raise SystemExit(f"No such user: {user_email}")
        user = {"id": u.id, "name": u.name, "role": u.role, "email": u.email}

    def target(inputs: dict) -> dict:
        out = agent.run_once(user, inputs["question"], mode=inputs.get("mode", "auto"))
        return {"answer": out["answer"], "tools": out["tools"], "sources": out["sources"],
                "web_sources": out["web_sources"]}
    return target


def run_offline(target) -> None:
    rows, totals = load_rows(), {}
    for row in rows:
        try:
            out = target({"question": row["question"], "mode": row.get("mode", "auto")})
        except Exception as e:
            print(f"[{row['id']}] ERROR {type(e).__name__}: {e}")
            continue
        print(f"\n[{row['id']}] tools={out['tools']}")
        for ev in ALL:
            r = ev(out, row)
            if r["score"] is None:
                continue
            totals.setdefault(r["key"], []).append(r["score"])
            print(f"   {'PASS' if r['score'] else 'FAIL'}  {r['key']}  {r['comment']}")
    print("\n=== summary ===")
    for k, v in sorted(totals.items()):
        print(f"{k:28s} {sum(v):.0f}/{len(v)}  ({100 * sum(v) / len(v):.0f}%)")


def run_langsmith(target, name: str) -> None:
    from langsmith import Client, evaluate
    client = Client()
    if not client.has_dataset(dataset_name=name):
        ds = client.create_dataset(name, description="ASTU Study Companion agent evaluation")
        rows = load_rows()
        client.create_examples(dataset_id=ds.id, inputs=[{"question": r["question"], "mode": r.get("mode", "auto")} for r in rows],
                               outputs=[r for r in rows])

    def wrap(fn):
        def ls_evaluator(run, example):
            return fn(run.outputs, example.outputs)
        ls_evaluator.__name__ = fn.__name__
        return ls_evaluator

    evaluate(target, data=name, evaluators=[wrap(f) for f in ALL], experiment_prefix="astu-agent",
             max_concurrency=1, metadata={"model": os.getenv("LLM_MODEL", "default")})
    print("Experiment finished. Open LangSmith > Datasets & Experiments to compare runs.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", required=True, help="e-mail of the account whose course access is used")
    ap.add_argument("--offline", action="store_true", help="print results locally instead of sending to LangSmith")
    ap.add_argument("--dataset", default="astu-study-companion-eval")
    a = ap.parse_args()
    tgt = make_target(a.user)
    if a.offline or not os.getenv("LANGSMITH_API_KEY"):
        run_offline(tgt)
    else:
        run_langsmith(tgt, a.dataset)
