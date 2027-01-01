"""Append-only, hash-chained audit log.

Each record carries the SHA-256 of the previous record, so deleting or editing a line
breaks the chain. `verify()` runs in CI and can run on a schedule in production.
Records hold redacted content only.
"""
from __future__ import annotations

import hashlib
import json
import threading
from datetime import UTC, datetime
from pathlib import Path

from .pii import redact

GENESIS = "0" * 64


def _canon(obj: dict) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


class AuditLog:
    def __init__(self, path: Path | None = None):
        self.path = path
        self._lock = threading.Lock()
        self.records: list[dict] = []
        self._prev = GENESIS
        if path and path.exists():
            for line in path.read_text().splitlines():
                rec = json.loads(line)
                self.records.append(rec)
                self._prev = rec["hash"]

    def append(self, event: str, actor: str, **fields) -> dict:
        with self._lock:
            body = {"ts": datetime.now(UTC).isoformat(), "event": event, "actor": redact(actor),
                    "prev": self._prev, **{k: _scrub(v) for k, v in fields.items()}}
            body["hash"] = hashlib.sha256(_canon(body).encode()).hexdigest()
            self.records.append(body)
            self._prev = body["hash"]
            if self.path:
                with self.path.open("a") as f:
                    f.write(_canon(body) + "\n")
        return body

    def verify(self) -> tuple[bool, str]:
        prev = GENESIS
        for i, rec in enumerate(self.records):
            if rec["prev"] != prev:
                return False, f"record {i}: prev hash mismatch"
            body = {k: v for k, v in rec.items() if k != "hash"}
            if hashlib.sha256(_canon(body).encode()).hexdigest() != rec["hash"]:
                return False, f"record {i}: content hash mismatch"
            prev = rec["hash"]
        return True, f"{len(self.records)} records, chain intact"

    def events(self, name: str | None = None) -> list[dict]:
        return [r for r in self.records if name is None or r["event"] == name]


def _scrub(v):
    if isinstance(v, str):
        return redact(v)
    if isinstance(v, dict):
        return {k: _scrub(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_scrub(x) for x in v]
    return v
