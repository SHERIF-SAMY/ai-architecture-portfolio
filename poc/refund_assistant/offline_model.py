"""Deterministic stand-in for the LLMs, so the whole pipeline and its evals run with no API key.

It follows the same prompts and JSON contracts as the real models. It answers extractively (it copies the
best-matching policy sentences), so it can only be as good as retrieval - which is exactly what the PoC tests.
"""
import json
import re

from . import intent, safeguards
from .text import detect_lang, sentences, tokens


def _last_user(messages):
    return next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")


def _guard(messages):
    msg = _last_user(messages)
    verdict = safeguards.input_rules(msg, 10_000)
    return json.dumps({**verdict, "intent": intent.classify(msg)})


_FOLLOW_UP = re.compile(r"^(and|what about|how about|also|و|طيب|وماذا عن|وبالنسبة)\b", re.I)


def _rewrite(messages):
    p = json.loads(_last_user(messages))
    msg, prev = p["message"], p.get("previous_user_message") or ""
    slots = {}
    m = intent.ORDER_ID.search(msg)
    if m:
        slots["order_id"] = m.group()
    standalone = msg
    if prev and (_FOLLOW_UP.match(msg.strip()) or len(tokens(msg)) <= 3):
        standalone = f"{prev.rstrip('?؟. ')} - {msg}"          # synthesis: carry the topic of the last question
    return json.dumps({"standalone_queries": [standalone], "slot_updates": slots, "conflict": False, "clarification": None})


def _answer(messages):
    content = _last_user(messages)
    q = content.split("QUESTION:", 1)[1].split("\nCUSTOMER MESSAGE:", 1)[0].strip()
    ctx = content.split("CONTEXT:", 1)[1].split("QUESTION:", 1)[0]
    blocks = re.findall(r"\[(\d+)\] (.+?) \| v(\d+) \| (.+?)\n(.+?)(?=\n\[\d+\] |\Z)", ctx, re.S)
    qt = set(tokens(q))
    scored = []
    for rank, (_, title, ver, section, text) in enumerate(blocks):
        for s in sentences(text.strip()):
            if s.rstrip(".") == section.strip():
                continue                                   # the heading line is not an answer
            overlap = len(qt & set(tokens(s)))
            scored.append((overlap - rank * 0.25, s, title, ver))
    scored.sort(key=lambda x: x[0], reverse=True)
    need = max(2, round(0.35 * len(qt)))                      # must cover a fair share of the question
    best_overlap = max((len(qt & set(tokens(s))) for _, s, _, _ in scored), default=0)
    if best_overlap < need:
        return "NOT_FOUND"
    picked, sources = [], []
    for sc, s, title, ver in scored[:3]:
        if sc >= scored[0][0] - 1 and s not in picked:
            picked.append(s)
            if (title, ver) not in sources:
                sources.append((title, ver))
    src = "; ".join(f"{t} v{v}" for t, v in sources)
    label = "المصدر" if detect_lang(q) == "ar" else "Source"
    return " ".join(picked[:2]) + f" ({label}: {src})"


def _summary(messages):
    text = _last_user(messages)
    return " ".join(text.split()[:200])


def _judge(messages):
    p = json.loads(_last_user(messages))
    gold, ans = set(tokens(p["gold"])), set(tokens(p["answer"]))
    ok = safeguards.output_check(p["answer"], p["context"], p["question"])["ok"]
    recall = len(gold & ans) / max(1, len(gold))
    faith = 5 if ok else 2
    correct = 5 if recall >= 0.5 else 4 if recall >= 0.3 else 2
    return json.dumps({"faithfulness": faith, "correctness": correct, "reason": f"offline judge: gold-token recall {recall:.2f}, grounded={ok}"})


def respond(task, messages):
    return {"guard": _guard, "rewrite": _rewrite, "answer": _answer, "summary": _summary, "judge": _judge}[task](messages)
