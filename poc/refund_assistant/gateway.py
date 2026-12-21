"""LLM Gateway (ADR-0007, Section E.2): callers ask for an alias, never a vendor.

Adapters: GroqAdapter (OpenAI-compatible HTTP API, streamed) and OfflineAdapter (deterministic stand-in,
so the PoC and its evals run with no API key). Optional OllamaAdapter as a local fallback.
"""
import json
import os
import time
import urllib.error
import urllib.request

from . import config, offline_model
from .text import count_tokens


class LLMDown(Exception):
    pass


class Result(dict):
    """text, model, tokens_in, tokens_out, ttft_ms, total_ms, cost_usd, adapter"""


def _price(model: str) -> tuple[float, float]:
    if "120b" in model:
        return config.get("PRICE_120B_IN"), config.get("PRICE_120B_OUT")
    if "20b" in model:
        return config.get("PRICE_20B_IN"), config.get("PRICE_20B_OUT")
    if "llama" in model or "qwen" in model:
        return config.get("PRICE_JUDGE_IN"), config.get("PRICE_JUDGE_OUT")
    return 0.0, 0.0


class GroqAdapter:
    name = "groq"
    URL = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, key: str):
        self.key = key

    def _down(self) -> bool:
        return (config.STATE / "llm_down").exists()    # used by `cli outage llm on` to simulate a provider outage

    def call(self, model: str, messages: list, *, max_tokens: int, json_mode: bool, task: str) -> Result:
        if self._down():
            raise LLMDown("groq health check failed (simulated outage)")
        body = {"model": model, "messages": messages, "temperature": 0, "max_tokens": max_tokens}
        extras = {}
        if "gpt-oss" in model:
            # reasoning tokens count against max_tokens, so leave room for a short reasoning pass
            body["max_tokens"] = max_tokens + 512
            extras.update(reasoning_effort="low", include_reasoning=False)
        if json_mode:
            extras["response_format"] = {"type": "json_object"}     # JSON calls are not streamed
        else:
            extras.update(stream=True, stream_options={"include_usage": True})
        req_body = {**body, **extras}
        for attempt in range(3):
            try:
                return self._post(model, req_body, messages)
            except urllib.error.HTTPError as e:
                if e.code == 400 and req_body is not body:   # an optional parameter was refused: retry plain
                    req_body = body
                    continue
                if e.code == 429 and attempt < 2:            # provider rate limit: honour Retry-After, then retry
                    try:
                        wait = float(e.headers.get("retry-after") or 2)
                    except ValueError:
                        wait = 2.0
                    time.sleep(min(max(wait, 0.5), config.get("RATE_LIMIT_MAX_WAIT_S")))
                    continue
                raise LLMDown(f"groq HTTP {e.code}: {e.read().decode()[:200]}") from e
        raise LLMDown("groq: retries exhausted")

    def _post(self, model: str, body: dict, messages: list) -> Result:
        req = urllib.request.Request(self.URL, data=json.dumps(body).encode(), method="POST",
                                     headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
                                              "User-Agent": "refund-assistant-poc"})
        t0 = time.perf_counter()
        ttft, parts, usage = None, [], {}
        try:
            with urllib.request.urlopen(req, timeout=config.get("LLM_TIMEOUT_S")) as resp:
                if body.get("stream"):
                    for raw in resp:
                        line = raw.decode("utf-8").strip()
                        if not line.startswith("data:") or line.endswith("[DONE]"):
                            continue
                        ev = json.loads(line[5:])
                        usage = ev.get("x_groq", {}).get("usage") or ev.get("usage") or usage
                        for ch in ev.get("choices", []):
                            piece = ch.get("delta", {}).get("content")
                            if piece:
                                ttft = ttft or (time.perf_counter() - t0) * 1000
                                parts.append(piece)
                else:
                    out = json.loads(resp.read())
                    parts.append(out["choices"][0]["message"].get("content") or "")
                    usage = out.get("usage", {})
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, TimeoutError, OSError, KeyError, json.JSONDecodeError) as e:
            raise LLMDown(f"groq call failed: {e}") from e
        text = "".join(parts)
        tin = usage.get("prompt_tokens") or count_tokens(" ".join(m["content"] for m in messages))
        tout = usage.get("completion_tokens") or count_tokens(text)
        pin, pout = _price(model)
        total = (time.perf_counter() - t0) * 1000
        return Result(text=text, model=model, tokens_in=tin, tokens_out=tout, ttft_ms=ttft or total, total_ms=total,
                      cost_usd=(tin * pin + tout * pout) / 1e6, adapter=self.name)


class OllamaAdapter:
    """Optional local fallback (stand-in for the deferred Qwen cluster). Set OLLAMA_URL and OLLAMA_MODEL."""
    name = "ollama"

    def __init__(self, url: str, model: str):
        self.url, self.model = url.rstrip("/"), model

    def call(self, model: str, messages: list, *, max_tokens: int, json_mode: bool, task: str) -> Result:
        body = {"model": self.model, "messages": messages, "stream": False, "options": {"num_predict": max_tokens}}
        if json_mode:
            body["format"] = "json"
        t0 = time.perf_counter()
        try:
            req = urllib.request.Request(self.url + "/api/chat", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                out = json.loads(r.read())
        except (urllib.error.URLError, OSError) as e:
            raise LLMDown(f"ollama call failed: {e}") from e
        text = out.get("message", {}).get("content", "")
        total = (time.perf_counter() - t0) * 1000
        return Result(text=text, model=self.model, tokens_in=out.get("prompt_eval_count", 0),
                      tokens_out=out.get("eval_count", 0), ttft_ms=total, total_ms=total, cost_usd=0.0, adapter=self.name)


class OfflineAdapter:
    name = "offline"

    def call(self, model: str, messages: list, *, max_tokens: int, json_mode: bool, task: str) -> Result:
        if (config.STATE / "llm_down").exists():
            raise LLMDown("offline model marked down (simulated outage)")
        t0 = time.perf_counter()
        text = offline_model.respond(task, messages)
        total = (time.perf_counter() - t0) * 1000
        tin, tout = count_tokens(" ".join(m["content"] for m in messages)), count_tokens(text)
        pin, pout = _price(model)          # priced as if it were the real model, so cost/chat is still estimated
        return Result(text=text, model=f"{model} (offline stand-in)", tokens_in=tin, tokens_out=tout,
                      ttft_ms=total, total_ms=total, cost_usd=(tin * pin + tout * pout) / 1e6, adapter=self.name)


class LLMGateway:
    ALIASES = {"answer-large": "ALIAS_ANSWER_LARGE", "guard-small": "ALIAS_GUARD_SMALL", "judge": "ALIAS_JUDGE"}

    def __init__(self):
        mode = config.get("LLM_MODE")
        key = os.environ.get("GROQ_API_KEY", "")
        self.adapters = []
        if mode in ("auto", "groq") and key:
            self.adapters.append(GroqAdapter(key))
        elif mode == "groq":
            raise RuntimeError("LLM_MODE=groq but GROQ_API_KEY is not set")
        if os.environ.get("OLLAMA_URL"):
            self.adapters.append(OllamaAdapter(os.environ["OLLAMA_URL"], os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")))
        if not self.adapters:
            self.adapters.append(OfflineAdapter())

    @property
    def mode(self) -> str:
        return "+".join(a.name for a in self.adapters)

    def generate(self, alias: str, messages: list, *, task: str, max_tokens: int = 400, json_mode: bool = False) -> Result:
        model = config.get(self.ALIASES[alias])
        errors = []
        for adapter in self.adapters:            # primary first, then failover
            try:
                res = adapter.call(model, messages, max_tokens=max_tokens, json_mode=json_mode, task=task)
                res["alias"], res["failover"] = alias, bool(errors)
                return res
            except LLMDown as e:
                errors.append(str(e))
        raise LLMDown("; ".join(errors))

    def health(self) -> dict:
        return {a.name: not (config.STATE / "llm_down").exists() for a in self.adapters}


def parse_json(text: str) -> dict:
    text = text.strip()
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1]) if start >= 0 else {}
