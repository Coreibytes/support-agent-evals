"""Conversation memory with retention and erasure.

SQLite so it runs anywhere; the interface is three calls so it swaps for Postgres or a
managed store. Transcripts are stored redacted (config `data.store_raw_pii: false`), so
the store never holds raw PII, and `erase(subject)` services deletion requests.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .config import policy
from .pii import redact


class ConversationStore:
    def __init__(self, path: Path | str = ":memory:"):
        self.db = sqlite3.connect(str(path))
        self.db.execute("""CREATE TABLE IF NOT EXISTS turns (
            id INTEGER PRIMARY KEY, conversation_id TEXT, subject TEXT, role TEXT,
            content TEXT, created_at TEXT)""")
        self.db.execute("CREATE INDEX IF NOT EXISTS ix_conv ON turns(conversation_id)")
        self.db.execute("CREATE INDEX IF NOT EXISTS ix_subject ON turns(subject)")
        self.cfg = policy()["data"]

    def append(self, conversation_id: str, subject: str, role: str, content) -> None:
        text = content if isinstance(content, str) else json.dumps(content)
        if not self.cfg.get("store_raw_pii", False):
            text = redact(text)
        self.db.execute("INSERT INTO turns(conversation_id, subject, role, content, created_at) VALUES (?,?,?,?,?)",
                        (conversation_id, subject, role, text, datetime.now(UTC).isoformat()))
        self.db.commit()

    def history(self, conversation_id: str, subject: str) -> list[dict]:
        rows = self.db.execute("SELECT role, content FROM turns WHERE conversation_id=? AND subject=? ORDER BY id", (conversation_id, subject))
        return [{"role": r, "content": c} for r, c in rows]

    def erase(self, subject: str) -> int:
        """Right-to-erasure: delete everything for a subject. Returns rows removed."""
        cur = self.db.execute("DELETE FROM turns WHERE subject=?", (subject,))
        self.db.commit()
        return cur.rowcount

    def purge_expired(self, now: datetime | None = None) -> int:
        cutoff = ((now or datetime.now(UTC)) - timedelta(days=self.cfg["retention_days"])).isoformat()
        cur = self.db.execute("DELETE FROM turns WHERE created_at < ?", (cutoff,))
        self.db.commit()
        return cur.rowcount
