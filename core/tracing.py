"""Optional LangSmith tracing. Disabled unless LANGSMITH_TRACING=true AND LANGSMITH_API_KEY are set.

When enabled, every agent turn becomes a LangSmith run with each tool call nested under it, which is what the
evaluation scripts in /evals use. NOTE: traces contain student questions and retrieved text; leave tracing off in
production unless you have the right to store that data (or set LANGSMITH_HIDE_INPUTS/OUTPUTS=true)."""
import contextlib
import logging
import os

from . import config

log = logging.getLogger("astu.tracing")
_KEYS = ("LANGSMITH_TRACING", "LANGSMITH_API_KEY", "LANGSMITH_PROJECT", "LANGSMITH_ENDPOINT",
         "LANGSMITH_HIDE_INPUTS", "LANGSMITH_HIDE_OUTPUTS")

try:
    from langsmith import trace as _trace
    from langsmith import traceable as _traceable
except Exception:  # langsmith not installed: everything below becomes a no-op
    _trace = _traceable = None


def init() -> bool:
    """Copy LANGSMITH_* values from Streamlit secrets into the environment (the SDK reads os.environ)."""
    for k in _KEYS:
        v = config.get(k)
        if v and not os.environ.get(k):
            os.environ[k] = v
    return enabled()


def enabled() -> bool:
    return os.getenv("LANGSMITH_TRACING", "").lower() == "true" and bool(os.getenv("LANGSMITH_API_KEY"))


def traceable(**kw):
    """Decorator: trace a function when LangSmith is installed (cheap no-op when tracing is off)."""
    def deco(fn):
        return _traceable(**kw)(fn) if _traceable else fn
    return deco


class _Noop:
    def end(self, **_):
        pass


class _Run:
    def __init__(self, rt):
        self.rt = rt

    def end(self, outputs=None, error=None):
        try:
            self.rt.end(outputs=outputs or {}, error=error)
        except Exception:
            log.debug("could not close LangSmith run", exc_info=True)


@contextlib.contextmanager
def turn(name: str, inputs: dict, metadata: dict | None = None):
    """Context manager wrapping one agent turn in a parent run."""
    if not (enabled() and _trace):
        yield _Noop()
        return
    with _trace(name=name, run_type="chain", inputs=inputs, metadata=metadata or {}) as rt:
        yield _Run(rt)
