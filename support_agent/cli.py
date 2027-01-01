"""Command line: chat with the live agent, or run operator tasks.

  python -m support_agent.cli chat "Where is my order 1002?" --email jane@example.com
  python -m support_agent.cli verify-audit      # check the hash chain in .runtime/audit.jsonl
  python -m support_agent.cli metrics           # latency/cost roll-up from .runtime/traces.jsonl
  python -m support_agent.cli erase <subject>   # right-to-erasure against the memory store
"""
from __future__ import annotations

import argparse
import json

from .agent import default_agent
from .audit import AuditLog
from .config import runtime_dir
from .memory import ConversationStore
from .pii import redact
from .telemetry import Span, summarise
from .types import Principal


def main(argv=None):
    ap = argparse.ArgumentParser(prog="support_agent")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("chat"); c.add_argument("message"); c.add_argument("--email", default="jane@example.com")
    c.add_argument("--role", default="customer"); c.add_argument("--conversation")
    sub.add_parser("verify-audit"); sub.add_parser("metrics")
    e = sub.add_parser("erase"); e.add_argument("subject")
    a = ap.parse_args(argv)
    rd = runtime_dir()
    if a.cmd == "chat":
        agent = default_agent(live=True, export=True)
        who = Principal(subject=a.email, role=a.role, email=a.email)
        r = agent.run(a.message, who, conversation_id=a.conversation)
        print(r.answer)
        print(f"\n-- conversation {r.conversation_id} · tier {r.tier} · ${r.cost_usd:.4f} · escalated={r.escalated} · refunded={r.refunded}")
        for t in r.trace:
            print(" ", redact(json.dumps(t))[:200])
    elif a.cmd == "verify-audit":
        ok, msg = AuditLog(rd / "audit.jsonl").verify()
        print(("OK " if ok else "BROKEN ") + msg)
        raise SystemExit(0 if ok else 1)
    elif a.cmd == "metrics":
        p = rd / "traces.jsonl"
        spans = [Span(d["trace_id"], d["span_id"], d["parent_span_id"], d["name"], d["start_time_unix_nano"],
                      d["end_time_unix_nano"], d["attributes"], d["status"]["code"].lower())
                 for d in map(json.loads, p.read_text().splitlines())] if p.exists() else []
        print(json.dumps(summarise(spans), indent=2))
    elif a.cmd == "erase":
        n = ConversationStore(rd / "memory.sqlite").erase(a.subject)
        print(f"erased {n} rows")


if __name__ == "__main__":
    main()
