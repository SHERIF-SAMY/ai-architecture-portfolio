"""Per-turn trace (Langfuse in production): hops with latency, tokens, cost, guard decisions. Stored masked, as JSONL."""
import json
import time
import uuid
from contextlib import contextmanager

from . import config


class Trace:
    def __init__(self, conversation_id: str):
        self.id = uuid.uuid4().hex[:12]
        self.conversation_id = conversation_id
        self.hops, self.llm_calls, self.events = [], [], {}
        self._t0 = time.perf_counter()
        self.first_token_ms = None

    @contextmanager
    def hop(self, name: str, budget_ms: int | None = None):
        t = time.perf_counter()
        try:
            yield
        finally:
            self.hops.append({"hop": name, "ms": round((time.perf_counter() - t) * 1000, 1), "budget_ms": budget_ms})

    def llm(self, res: dict, task: str):
        self.llm_calls.append({"task": task, "alias": res["alias"], "model": res["model"], "tokens_in": res["tokens_in"],
                               "tokens_out": res["tokens_out"], "ms": round(res["total_ms"], 1),
                               "ttft_ms": round(res["ttft_ms"], 1), "cost_usd": res["cost_usd"], "failover": res["failover"]})

    def mark_first_token(self, extra_ms: float = 0.0):
        self.first_token_ms = round((time.perf_counter() - self._t0) * 1000 - extra_ms, 1)

    @property
    def total_ms(self):
        return round((time.perf_counter() - self._t0) * 1000, 1)

    @property
    def cost(self):
        return sum(c["cost_usd"] for c in self.llm_calls)

    def save(self, record: dict):
        config.STATE.mkdir(exist_ok=True)
        with open(config.STATE / "traces.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"trace_id": self.id, "conversation_id": self.conversation_id, "hops": self.hops,
                                "llm_calls": self.llm_calls, "events": self.events, **record}, ensure_ascii=False) + "\n")
