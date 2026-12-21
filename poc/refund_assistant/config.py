"""Every number in [brackets] in the architecture document lives here, so evaluation can tune it."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
STATE = ROOT / ".state"          # git-ignored: index, chat DB, traces


def _load_env() -> None:
    """Tiny .env reader (no dependency). Real environment variables win."""
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()

DEFAULTS = {
    # ingestion (A4-A8)
    "CHUNK_MAX_WORDS": 120,          # stand-in for [~500 tokens]; policy sections are short
    "EMBEDDING_MODEL": "emb-offline-v1",   # ONE pinned id, read by ingestion and query (ADR-0006)
    # retrieval (B6-B7)
    "TOP_K": 20,
    "TOP_N": 5,
    "MIN_RERANK_SCORE": 0.12,        # [tau]: below it we say "not in our policies"
    # context (C.2)
    "VERBATIM_TURNS": 6,
    "SUMMARY_EVERY": 4,
    "MAX_PROMPT_TOKENS": 6000,
    "MAX_ANSWER_TOKENS": 350,
    # safeguards (D.2) - switches exist so the release gate can be shown blocking a bad change
    "INPUT_GUARD": "on",
    "OUTPUT_GUARD": "on",
    "REWRITE": "on",
    "MAX_INPUT_CHARS": 1000,
    # gateway (E.2)
    "LLM_MODE": "auto",              # auto = Groq if GROQ_API_KEY is set, else offline
    "ALIAS_ANSWER_LARGE": "openai/gpt-oss-120b",
    "ALIAS_GUARD_SMALL": "openai/gpt-oss-20b",
    "ALIAS_JUDGE": "qwen/qwen3.8-27b",   # different family from the GPT-OSS generator (D.3); llama-3.3-70b is no longer served on Groq
    "LLM_TIMEOUT_S": 20,
    "RATE_LIMIT_MAX_WAIT_S": 15,    # longest single wait on a 429 before retrying
    "EVAL_TURN_GAP_S": 13,          # eval pacing on Groq free tier (10 req/min on gpt-oss-20b, 2 guard-small calls per turn)
    # prices per 1M tokens, Groq Dec 2026 (C.5)
    "PRICE_120B_IN": 0.33, "PRICE_120B_OUT": 0.71,
    "PRICE_20B_IN": 0.17, "PRICE_20B_OUT": 0.36,
    "PRICE_JUDGE_IN": 0.59, "PRICE_JUDGE_OUT": 0.79,
}

_overrides: dict = {}


def get(key: str):
    if key in _overrides:
        return _overrides[key]
    default = DEFAULTS[key]
    raw = os.environ.get(key)
    if raw is None:
        return default
    return type(default)(raw) if not isinstance(default, str) else raw


def set_override(key: str, value: str) -> None:
    default = DEFAULTS[key]
    _overrides[key] = type(default)(value) if not isinstance(default, str) else value


def clear_overrides() -> None:
    _overrides.clear()


def collection_name() -> str:
    """The Qdrant-style collection carries the embedding model id (ADR-0006)."""
    return f"policies_{get('EMBEDDING_MODEL')}"
