"""Central configuration. Reads Streamlit secrets first, then environment variables."""
import os

import streamlit as st


def get(key: str, default: str | None = None) -> str | None:
    try:
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass  # no secrets file (Docker / Render / tests) -> fall back to env vars
    return os.getenv(key, default)


def _int(key: str, default: int) -> int:
    try:
        return int(get(key, str(default)))
    except (TypeError, ValueError):
        return default


def _float(key: str, default: float) -> float:
    try:
        return float(get(key, str(default)))
    except (TypeError, ValueError):
        return default


APP_NAME = "ASTU Study Companion"
TAGLINE = "Your Intelligent Academic Learning Partner."
MOTTO = "Learn smarter. Research deeper. Achieve more."

DATABASE_URL = get("DATABASE_URL", "")
LLM_PROVIDER = (get("LLM_PROVIDER", "gemini") or "gemini").lower()
GOOGLE_API_KEY = get("GOOGLE_API_KEY")
OPENAI_API_KEY = get("OPENAI_API_KEY")

_defaults = {
    "gemini": ("gemini-3.5-flash-lite", "gemini-embedding-001", 768),
    "openai": ("gpt-4o-mini", "text-embedding-3-small", 1536),
}[LLM_PROVIDER if LLM_PROVIDER in ("gemini", "openai") else "gemini"]

LLM_MODEL = get("LLM_MODEL", _defaults[0])
EMBED_MODEL = get("EMBED_MODEL", _defaults[1])
# NOTE: changing the embedding model/dimension later requires re-ingesting all PDFs.
EMBED_DIM = _int("EMBED_DIM", _defaults[2])

VECTOR_TABLE = get("VECTOR_TABLE", "astu_chunks")
TOP_K = _int("TOP_K", 5)
CHUNK_SIZE = _int("CHUNK_SIZE", 800)
CHUNK_OVERLAP = _int("CHUNK_OVERLAP", 150)
RETRIEVAL_MIN_SCORE = _float("RETRIEVAL_MIN_SCORE", 0.0)  # cosine similarity floor (0 = off)

ADMIN_EMAIL = (get("ADMIN_EMAIL", "") or "").strip().lower()
ADMIN_PASSWORD = get("ADMIN_PASSWORD", "")
ADMIN_SYNC_PASSWORD = (get("ADMIN_SYNC_PASSWORD", "false") or "").lower() == "true"
ALLOWED_EMAIL_DOMAIN = (get("ALLOWED_EMAIL_DOMAIN", "") or "").strip().lower()
DAILY_MESSAGE_LIMIT = _int("DAILY_MESSAGE_LIMIT", 100)

# --- agent limits
AGENT_MAX_STEPS = _int("AGENT_MAX_STEPS", 10)
AGENT_TIMEOUT_S = _int("AGENT_TIMEOUT_S", 120)
MAX_TOOL_CALLS = _int("MAX_TOOL_CALLS", 10)
MAX_WEB_SEARCHES = _int("MAX_WEB_SEARCHES", 3)

# --- uploads
MAX_UPLOAD_MB = _int("MAX_UPLOAD_MB", 50)
MAX_AVATAR_MB = _int("MAX_AVATAR_MB", 2)
MAX_STORED_PDF_MB = _int("MAX_STORED_PDF_MB", 30)  # originals larger than this are indexed but not kept

# --- password reset e-mail (SMTP). Leave SMTP_HOST empty to disable e-mail reset.
SMTP_HOST = get("SMTP_HOST", "")
SMTP_PORT = _int("SMTP_PORT", 587)
SMTP_USER = get("SMTP_USER", "")
SMTP_PASSWORD = get("SMTP_PASSWORD", "")
SMTP_FROM = get("SMTP_FROM", "") or SMTP_USER
RESET_CODE_MINUTES = _int("RESET_CODE_MINUTES", 10)
