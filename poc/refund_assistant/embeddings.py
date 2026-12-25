"""Embedding Service (shared by Path A and Path B).

Offline stand-in: a hashed bag of words + character 4-grams, 1,024 dimensions, L2-normalised.
It is deterministic and needs no download. Production uses a multilingual embedding model in-country;
the contract (one pinned model id for both paths) is the same.
"""
import hashlib
import math

from . import config
from .text import normalize, tokens

DIM = 1024
MODEL_ID = "emb-offline-v1"


def _h(feature: str) -> int:
    return int.from_bytes(hashlib.blake2b(feature.encode(), digest_size=4).digest(), "big") % DIM


def embed(text: str, lane: str = "online") -> list[float]:
    model = config.get("EMBEDDING_MODEL")
    if model != MODEL_ID:
        raise RuntimeError(f"unknown embedding model {model!r}; this service only serves {MODEL_ID}")
    vec = [0.0] * DIM
    toks = tokens(text)
    for t in toks:
        vec[_h("w:" + t)] += 1.0
    flat = " ".join(toks) or normalize(text)
    for i in range(max(0, len(flat) - 3)):
        vec[_h("c:" + flat[i:i + 4])] += 0.3
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))
