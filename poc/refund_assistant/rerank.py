"""Re-ranker stand-in. Production uses a cross-encoder on CPU; here: query-term coverage blended with the vector score."""
from .text import tokens


def rerank(query: str, hits: list[dict], top_n: int) -> list[dict]:
    q = set(tokens(query))
    out = []
    for h in hits:
        t = set(tokens(h["section"] + " " + h["text"]))
        coverage = len(q & t) / max(1, len(q))
        out.append({**h, "rerank_score": round(0.6 * coverage + 0.4 * h["score"], 4)})
    out.sort(key=lambda h: h["rerank_score"], reverse=True)
    return out[:top_n]
