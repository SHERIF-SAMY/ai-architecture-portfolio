"""Local web console for the PoC: customer chat on the left, the architecture's inside view on the right.

    cd poc
    python -m refund_assistant.server            # then open http://127.0.0.1:8000

Standard library only. Binds to 127.0.0.1, so it is reachable from this machine only.
"""
import argparse
import json
import mimetypes
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from . import config, ingest, tools, vectorstore
from .pipeline import BUDGET, Assistant

WEB = Path(__file__).resolve().parent / "web"
DIAGRAMS = config.ROOT.parent / "diagrams"
TOGGLES = ("INPUT_GUARD", "REWRITE", "OUTPUT_GUARD")          # switches the console may flip (D.3 demo)
LOCK = threading.Lock()                                      # one turn at a time: the PoC is a single replica
STATE = {"bot": None}


def bot() -> Assistant:
    if STATE["bot"] is None:
        if not (config.STATE / f"{config.collection_name()}.json").exists():
            ingest.run(verbose=False)
        STATE["bot"] = Assistant()
    return STATE["bot"]


def status() -> dict:
    b = bot()
    col = vectorstore.load()
    docs = {}
    for pt in col.get("points", []):
        p = pt["payload"]
        d = docs.setdefault(p["doc_id"], {"doc_id": p["doc_id"], "title": p.get("title"), "version": p.get("version"),
                                          "lang": p.get("lang"), "effective_date": p.get("effective_date"), "chunks": 0})
        d["chunks"] += 1
    return {
        "mode": b.gw.mode,
        "aliases": {k: config.get(v) for k, v in b.gw.ALIASES.items()},
        "embedding_model": config.get("EMBEDDING_MODEL"),
        "collection": config.collection_name(),
        "documents": sorted(docs.values(), key=lambda d: d["doc_id"]),
        "outages": {"vector_db": (config.STATE / "vector_db_down").exists(), "llm": (config.STATE / "llm_down").exists()},
        "toggles": {k: config.get(k) for k in TOGGLES},
        "retrieval": {k: config.get(k) for k in ("TOP_K", "TOP_N", "MIN_RERANK_SCORE")},
        "budget": BUDGET,
        "users": [{"user_id": "u-1001", "orders": ["100045"]}, {"user_id": "u-1002", "orders": ["100046"]}],
        "tools": [{"name": k, "class": v["class"], "callable": v.get("callable", True),
                   "roles": v.get("allowed_roles", [])} for k, v in tools.REGISTRY.items()],
    }


def run_evals(llm_judge: bool) -> dict:
    sys.path.insert(0, str(config.ROOT))
    from evals import run_evals as ev                       # noqa: PLC0415 (lazy: only when asked)
    report = ev.run(use_llm_judge=llm_judge)
    bpath = ev.HERE / f"baseline-{report['mode'].split('+')[0]}.json"
    baseline = json.loads(bpath.read_text(encoding="utf-8")) if bpath.exists() else None
    fails = ev.gate(report, baseline)
    gates = json.loads((ev.HERE / "gates.json").read_text(encoding="utf-8"))
    (ev.HERE / "last_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return {**report, "gates": {k: v for k, v in gates.items() if isinstance(v, dict)}, "max_drop": gates["max_drop"],
            "baseline": baseline["metrics"] if baseline else None, "fails": fails, "allowed": not fails,
            "overrides": {k: config.get(k) for k in TOGGLES}}


class Handler(BaseHTTPRequestHandler):
    server_version = "RefundAssistantPoC/1.0"

    def log_message(self, fmt, *args):                       # quiet console; traces go to .state/traces.jsonl
        pass

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200):
        self._send(code, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"), "application/json; charset=utf-8")

    def _file(self, path: Path):
        if not path.is_file():
            return self._json({"error": "not found"}, 404)
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype == "application/javascript":
            ctype += "; charset=utf-8"
        self._send(200, path.read_bytes(), ctype)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self._file(WEB / "index.html")
        if path.startswith("/static/"):
            name = Path(path).name
            return self._file(WEB / name)
        if path.startswith("/diagrams/"):
            name = Path(path).name
            if not name.endswith(".png"):
                return self._json({"error": "not found"}, 404)
            return self._file(DIAGRAMS / name)
        if path == "/api/status":
            with LOCK:
                return self._json(status())
        return self._json({"error": "not found"}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._json({"error": "bad JSON"}, 400)
        try:
            with LOCK:
                if path == "/api/chat":
                    msg = str(body.get("message", "")).strip()
                    if not msg:
                        return self._json({"error": "empty message"}, 400)
                    user = body.get("user_id") if body.get("user_id") in ("u-1001", "u-1002") else "u-1001"
                    r = bot().ask(msg, {"user_id": user, "role": "customer"}, body.get("conversation_id"))
                    r.pop("context", None)                   # chunk text stays server side
                    return self._json(r)
                if path == "/api/outage":
                    comp, on = body.get("component"), bool(body.get("on"))
                    config.STATE.mkdir(exist_ok=True)
                    if comp == "vector_db":
                        vectorstore.set_down(on)
                    elif comp == "llm":
                        flag = config.STATE / "llm_down"
                        flag.write_text("down") if on else flag.unlink(missing_ok=True)
                    else:
                        return self._json({"error": "unknown component"}, 400)
                    return self._json(status())
                if path == "/api/toggle":
                    key, val = body.get("key"), body.get("value")
                    if key not in TOGGLES or val not in ("on", "off"):
                        return self._json({"error": "unknown switch"}, 400)
                    config.set_override(key, val)
                    return self._json(status())
                if path == "/api/reset-config":
                    config.clear_overrides()
                    vectorstore.set_down(False)
                    (config.STATE / "llm_down").unlink(missing_ok=True)
                    return self._json(status())
                if path == "/api/ingest":
                    report = ingest.run(verbose=False)
                    return self._json({"report": report, "status": status()})
                if path == "/api/evals":
                    return self._json(run_evals(bool(body.get("llm_judge", True))))
        except Exception as e:  # noqa: BLE001  (show the error in the console instead of a dropped request)
            return self._json({"error": f"{type(e).__name__}: {e}"}, 500)
        return self._json({"error": "not found"}, 404)


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="refund_assistant.server")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args(argv)
    with LOCK:
        mode = bot().gw.mode
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}"
    print(f"Policy & Refund Assistant console on {url}  (LLM adapters: {mode})  Ctrl+C to stop")
    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
