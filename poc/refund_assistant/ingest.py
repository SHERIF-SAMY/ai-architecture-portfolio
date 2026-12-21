"""Path A (offline): A2 hash-on-write → A3 object storage → A4 parse → A5 chunk + metadata → A6 sync → A7 embed → A8 upsert.

In production Airflow runs this as the hourly `policy_ingest` DAG (ADR-0010). Here: `python -m refund_assistant.cli ingest`.
"""
import hashlib
import json
import re

from . import config, vectorstore
from .embeddings import embed
from .safeguards import mask_pii


def _manifest_path():
    return config.STATE / "manifest.json"


def _read_manifest() -> dict:
    p = _manifest_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def parse(raw: str) -> tuple[dict, str]:
    meta, body = {}, raw
    m = re.match(r"---\n(.*?)\n---\n(.*)", raw, re.S)
    if m:
        for line in m.group(1).splitlines():
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
        body = m.group(2)
    return meta, body


def chunk(meta: dict, body: str) -> list[dict]:
    """Heading-aware chunks; FAQ docs give one chunk per Q&A. Long sections split with ~10% overlap."""
    max_words = config.get("CHUNK_MAX_WORDS")
    out = []
    for sec in re.split(r"\n(?=## )", body):
        lines = sec.strip().splitlines()
        if not lines or not lines[0].startswith("## "):
            continue
        heading, text = lines[0][3:].strip(), " ".join(l.strip() for l in lines[1:] if l.strip())
        words = text.split()
        step = max(1, int(max_words * 0.9))
        for part, start in enumerate(range(0, max(1, len(words)), step)):
            piece = " ".join(words[start:start + max_words])
            out.append({
                "id": f"{meta['doc_id']}#{len(out)}",
                "doc_id": meta["doc_id"], "title": meta.get("title", meta["doc_id"]),
                "version": int(meta.get("version", 1)), "section": heading,
                "lang": meta.get("lang", "en"), "policy_type": meta.get("policy_type", ""),
                "effective_date": meta.get("effective_date", ""),
                "text": f"{heading}. {piece}",
            })
    return out


def run(verbose: bool = True) -> dict:
    """Sync the collection with data/policies: only changed docs are re-embedded, removed docs are deleted."""
    manifest = _read_manifest()
    seen, report = set(), {"added": [], "updated": [], "unchanged": [], "deleted": [], "chunks_written": 0}
    obj_store = config.STATE / "object_store"
    obj_store.mkdir(parents=True, exist_ok=True)
    for f in sorted((config.DATA / "policies").glob("*.md")):
        raw = f.read_text(encoding="utf-8")
        masked, _ = mask_pii(raw)                         # A2: PII hashed/masked before anything is stored
        sha = hashlib.sha256(masked.encode()).hexdigest()
        meta, body = parse(masked)
        doc_id = meta["doc_id"]
        seen.add(doc_id)
        if manifest.get(doc_id, {}).get("sha256") == sha and manifest[doc_id].get("model") == config.get("EMBEDDING_MODEL"):
            report["unchanged"].append(doc_id)
            continue
        (obj_store / f.name).write_text(masked, encoding="utf-8")   # A3
        vectorstore.delete_by_doc(doc_id)                            # A6: old version's chunks go
        chunks = chunk(meta, body)                                   # A4-A5
        points = [{"id": c["id"], "vector": embed(c["text"], lane="batch"), "payload": c} for c in chunks]  # A7
        vectorstore.upsert(points)                                   # A8
        report["updated" if doc_id in manifest else "added"].append(doc_id)
        report["chunks_written"] += len(points)
        manifest[doc_id] = {"sha256": sha, "version": meta.get("version"), "model": config.get("EMBEDDING_MODEL"),
                            "chunks": [c["id"] for c in chunks]}
    for doc_id in [d for d in manifest if d not in seen]:
        vectorstore.delete_by_doc(doc_id)
        report["deleted"].append(doc_id)
        manifest.pop(doc_id)
    col = vectorstore.load()
    col["model"] = config.get("EMBEDDING_MODEL")
    vectorstore.save(col)
    _manifest_path().write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if verbose:
        print(f"collection {config.collection_name()}: {len(col['points'])} chunks")
        for k in ("added", "updated", "unchanged", "deleted"):
            print(f"  {k:9}: {', '.join(report[k]) or '-'}")
    return report
