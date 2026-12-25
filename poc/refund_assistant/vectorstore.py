"""Vector DB stand-in (Qdrant in production): one JSON collection per embedding model id."""
import json

from . import config
from .embeddings import cosine


class VectorDBDown(Exception):
    pass


def _path():
    return config.STATE / f"{config.collection_name()}.json"


def _down_flag():
    return config.STATE / "vector_db_down"


def set_down(down: bool) -> None:
    config.STATE.mkdir(exist_ok=True)
    if down:
        _down_flag().write_text("down")
    elif _down_flag().exists():
        _down_flag().unlink()


def healthy() -> bool:
    return not _down_flag().exists() and _path().exists()


def load() -> dict:
    if not _path().exists():
        return {"model": config.get("EMBEDDING_MODEL"), "points": []}
    return json.loads(_path().read_text(encoding="utf-8"))


def save(col: dict) -> None:
    config.STATE.mkdir(exist_ok=True)
    _path().write_text(json.dumps(col, ensure_ascii=False), encoding="utf-8")


def upsert(points: list[dict]) -> None:
    col = load()
    ids = {p["id"] for p in points}
    col["points"] = [p for p in col["points"] if p["id"] not in ids] + points
    save(col)


def delete_by_doc(doc_id: str) -> int:
    col = load()
    before = len(col["points"])
    col["points"] = [p for p in col["points"] if p["payload"]["doc_id"] != doc_id]
    save(col)
    return before - len(col["points"])


def search(vector: list[float], k: int, lang: str | None = None) -> list[dict]:
    if not healthy():
        raise VectorDBDown("vector DB health check failed")
    col = load()
    if col["model"] != config.get("EMBEDDING_MODEL"):
        raise RuntimeError("collection was built with a different embedding model")  # never mix spaces
    hits = []
    for p in col["points"]:
        if lang and p["payload"]["lang"] != lang:
            continue
        hits.append({**p["payload"], "id": p["id"], "score": cosine(vector, p["vector"])})
    hits.sort(key=lambda h: h["score"], reverse=True)
    return hits[:k]
