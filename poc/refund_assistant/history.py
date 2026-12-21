"""Chatbot DB (PostgreSQL in production, SQLite here) with hybrid compaction (Section C.2)."""
import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
  conversation_id TEXT PRIMARY KEY, user_id_hash TEXT NOT NULL, summary TEXT DEFAULT '',
  summary_upto INTEGER DEFAULT 0, slots TEXT DEFAULT '{}', started_at TEXT, last_active_at TEXT);
CREATE TABLE IF NOT EXISTS turns (
  conversation_id TEXT, turn_no INTEGER, role TEXT, text_masked TEXT, intent TEXT, tokens INTEGER,
  trace_id TEXT, created_at TEXT, PRIMARY KEY (conversation_id, turn_no));
"""


class ChatDB:
    def __init__(self, path=None):
        config.STATE.mkdir(exist_ok=True)
        self.db = sqlite3.connect(path or config.STATE / "chat.db", check_same_thread=False)
        self.db.executescript(SCHEMA)

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()

    def start(self, user_id: str) -> str:
        cid = str(uuid.uuid4())
        uh = hashlib.sha256(user_id.encode()).hexdigest()[:16]     # never store the raw id
        self.db.execute("INSERT INTO conversations VALUES (?,?,?,?,?,?,?)", (cid, uh, "", 0, "{}", self._now(), self._now()))
        self.db.commit()
        return cid

    def context(self, cid: str) -> dict:
        row = self.db.execute("SELECT summary, summary_upto, slots FROM conversations WHERE conversation_id=?", (cid,)).fetchone()
        n = config.get("VERBATIM_TURNS")
        turns = self.db.execute("SELECT turn_no, role, text_masked FROM turns WHERE conversation_id=? ORDER BY turn_no DESC LIMIT ?",
                                (cid, n * 2)).fetchall()[::-1]
        return {"summary": row[0], "summary_upto": row[1], "slots": json.loads(row[2]),
                "turns": [{"role": r, "text": t} for _, r, t in turns]}

    def add_turn(self, cid: str, role: str, text_masked: str, intent: str, tokens: int, trace_id: str) -> int:
        n = self.db.execute("SELECT COALESCE(MAX(turn_no),0)+1 FROM turns WHERE conversation_id=?", (cid,)).fetchone()[0]
        self.db.execute("INSERT INTO turns VALUES (?,?,?,?,?,?,?,?)", (cid, n, role, text_masked, intent, tokens, trace_id, self._now()))
        self.db.execute("UPDATE conversations SET last_active_at=? WHERE conversation_id=?", (self._now(), cid))
        self.db.commit()
        return n

    def update_slots(self, cid: str, updates: dict) -> dict:
        slots = self.context(cid)["slots"]
        slots.update({k: v for k, v in updates.items() if v})        # newer value overwrites the old one
        self.db.execute("UPDATE conversations SET slots=? WHERE conversation_id=?", (json.dumps(slots), cid))
        self.db.commit()
        return slots

    def needs_compaction(self, cid: str) -> list[str]:
        """Return the turns to fold into the summary: everything older than the last [6] user+bot pairs,
        refreshed every [4] turns."""
        row = self.db.execute("SELECT summary_upto FROM conversations WHERE conversation_id=?", (cid,)).fetchone()
        total = self.db.execute("SELECT COUNT(*) FROM turns WHERE conversation_id=?", (cid,)).fetchone()[0]
        keep = config.get("VERBATIM_TURNS") * 2
        upto = total - keep
        if upto <= row[0] or (upto - row[0]) < config.get("SUMMARY_EVERY"):
            return []
        rows = self.db.execute("SELECT role, text_masked FROM turns WHERE conversation_id=? AND turn_no>? AND turn_no<=? ORDER BY turn_no",
                               (cid, row[0], upto)).fetchall()
        self._pending_upto = upto
        return [f"{r}: {t}" for r, t in rows]

    def save_summary(self, cid: str, summary: str) -> None:
        self.db.execute("UPDATE conversations SET summary=?, summary_upto=? WHERE conversation_id=?",
                        (summary, getattr(self, "_pending_upto", 0), cid))
        self.db.commit()
