"""Write a short chain, tamper with it, and prove verification catches it. Runs in CI."""
import json
import sys
import tempfile
from pathlib import Path

from support_agent.audit import AuditLog

with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "audit.jsonl"
    log = AuditLog(p)
    for i in range(5):
        log.append("selftest", "ci", i=i, note="customer jane@example.com")
    ok, msg = AuditLog(p).verify()
    assert ok, msg
    assert "jane@example.com" not in p.read_text(), "PII reached the audit log"
    lines = p.read_text().splitlines()
    rec = json.loads(lines[2]); rec["i"] = 99
    lines[2] = json.dumps(rec, sort_keys=True, separators=(",", ":"))
    p.write_text("\n".join(lines) + "\n")
    ok, msg = AuditLog(p).verify()
    assert not ok, "tampering was not detected"
print("audit self-test ok: chain verifies, tampering detected, log is PII-free")
sys.exit(0)
