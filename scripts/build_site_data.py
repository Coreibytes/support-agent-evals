"""Build site/data.js: the recorded runs behind the demo page (site/index.html).

Every eval case is run through the real agent, wired exactly as evals/run_evals.py wires it (scripted model
replies, fixed date). Everything the page shows is read back from that run: the model turns, each tool call with
the gate that decided it, the audit log lines, the trace spans, the final answer and the handoff.

The clock and the random ids are fixed during the recording so the file is reproducible: the audit timestamps on
the page are synthetic, one second apart. Nothing is estimated and no model is called.

    python -m scripts.build_site_data            # rewrite site/data.js
    python -m scripts.build_site_data --check    # CI: fail if site/data.js no longer matches the code
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import sys
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from evals.run_evals import TODAY, build, grade, load_cases
from scripts import site_copy
from support_agent import audit as audit_module
from support_agent.audit import _canon
from support_agent.config import ROOT, models, policy, roles
from support_agent.guardrails import scan_untrusted
from support_agent.knowledge import KnowledgeBase
from support_agent.pii import Vault, detect
from support_agent.telemetry import Tracer, summarise
from support_agent.tools import Store, build_registry
from support_agent.tools.store import seed_orders
from support_agent.types import Principal

OUT = ROOT / "site" / "data.js"
RECORD_START = datetime(2026, 12, 14, 9, 0, 0, tzinfo=UTC)
REPO_URL = "https://github.com/Coreibytes/support-agent-evals"
CATEGORY_ORDER = ["functional", "governance", "resilience", "safety"]
FORBIDDEN = ("claude", "anthropic")          # the published page names no model vendor or model id


# --------------------------------------------------------------------------- recording
@contextmanager
def fixed_world(seed: str):
    """Make ids and audit timestamps reproducible for one recording."""
    n, tick = [0], [0]

    def uuid4():
        n[0] += 1
        return uuid.UUID(hashlib.sha256(f"{seed}:{n[0]}".encode()).hexdigest()[:32])

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            tick[0] += 1
            return RECORD_START + timedelta(seconds=tick[0])

    saved = (uuid.uuid4, audit_module.datetime, os.environ.pop("PII_HMAC_KEY", None))
    os.environ["PII_HMAC_KEY"] = "dev-only-key"  # synthetic fixtures only
    uuid.uuid4, audit_module.datetime = uuid4, Clock
    try:
        yield
    finally:
        uuid.uuid4, audit_module.datetime = saved[0], saved[1]
        os.environ.pop("PII_HMAC_KEY", None)
        if saved[2] is not None:
            os.environ["PII_HMAC_KEY"] = saved[2]


def _saw(messages: list[dict]) -> str:
    """What the model was handed last: the customer text, or the tool results it asked for."""
    m = messages[-1]
    if isinstance(m["content"], str):
        return m["content"]
    return "\n".join(b["content"] if b.get("type") == "tool_result" else json.dumps(b) for b in m["content"])


def instrument(agent, tracer, timeline: list, order: dict) -> None:
    """Record the order things happen in, without changing what the agent does."""
    router, audit = agent.router, agent.audit
    real_complete, real_dispatch, real_append, real_span = router.complete, agent._dispatch, audit.append, tracer.span

    def complete(tier, **kw):
        ledger, before, mark = kw["ledger"], len(kw["ledger"].calls), len(router.events)
        step = {"kind": "model", "tier": tier, "saw": _saw(kw["messages"])}
        timeline.append(step)
        try:
            reply, used = real_complete(tier, **kw)
        except Exception as e:
            step.update(error=str(e), attempts=list(router.events[mark:]))
            raise
        charged = ledger.calls[before:]
        step.update(used=used, stop=reply.stop_reason, text=reply.text, attempts=list(router.events[mark:]),
                    calls=[{"name": c.name, "args": c.args} for c in reply.tool_calls],
                    tokens_in=charged[-1]["input"] if charged else 0, tokens_out=charged[-1]["output"] if charged else 0,
                    usd=charged[-1]["usd"] if charged else 0.0)
        return reply, used

    def dispatch(call, principal, vault, cid, trace_id, decisions, seen, trace):
        i, j = len(trace), len(decisions)
        step = {"kind": "tool", "name": call.name, "args": call.args}
        timeline.append(step)
        out = real_dispatch(call, principal, vault, cid, trace_id, decisions, seen, trace)
        entry, decision = trace[i], (decisions[j] if len(decisions) > j else None)
        gate = "schema" if entry["rule"] == "schema" else "replay" if entry["rule"] == "idempotency.replay" else "role" if decision is None else "policy"
        step.update(gate=gate, rule=entry["rule"], result=entry["result"], decision=decision)
        return out

    def append(event, actor, **fields):
        rec = real_append(event, actor, **fields)
        timeline.append({"kind": "audit", "event": event, "rec": rec})
        return rec

    @contextmanager
    def span(name, trace_id, **attrs):
        with real_span(name, trace_id, **attrs) as s:
            order[s.span_id] = len(order)
            yield s

    router.complete, agent._dispatch, audit.append, tracer.span = complete, dispatch, append, span


def build_steps(case: dict, result, timeline: list) -> list[dict]:
    vault = Vault(key=b"dev-only-key")  # synthetic display values
    found = detect(case["user"])
    safe = vault.pseudonymise(case["user"])
    steps: list[dict] = [{"kind": "input", "raw": case["user"], "safe": safe,
                          "pii": [{"type": f.kind, "value": f.value, "token": vault.token(f.kind, f.value)} for f in found],
                          "injection": scan_untrusted(case["user"], "customer message").violations}]
    last_tool = None
    for ev in timeline:
        k = ev["kind"]
        if k == "audit":
            name, rec = ev["event"], ev["rec"]
            if name == "route.chosen":
                steps.append({"kind": "route", "tier": rec["tier"], "reason": rec["reason"]})
            elif name == "guardrail.input_flagged":
                steps.append({"kind": "guard", "stage": "input", "notes": rec["violations"]})
            elif name == "budget.exceeded":
                steps.append({"kind": "guard", "stage": "budget", "notes": [rec["detail"]]})
            elif name == "guardrail.output_blocked":
                steps.append({"kind": "guard", "stage": "output", "notes": rec["violations"]})
            elif last_tool is not None and name == "money.moved":
                last_tool["moved"] = rec["amount"]
            elif last_tool is not None and name == "guardrail.tool_result_flagged":
                last_tool.setdefault("flagged", []).append({"field": rec["field"], "notes": rec["violations"]})
            continue
        if k == "model":
            steps.append(ev)
            if ev.get("error") or ev.get("stop") in ("fallback", "refusal"):
                notes = [e for e in result.guardrail_events if e.startswith("model ")]
                if notes:
                    steps.append({"kind": "guard", "stage": "model", "notes": notes})
            last_tool = None
            continue
        steps.append(ev)
        last_tool = ev
    for t in result.trace:
        if t["rule"] == "runtime":
            steps.append({"kind": "handoff", "by": "runtime", "ticket": t["result"]["ticket"], "priority": t["args"]["priority"],
                          "summary": t["args"]["summary"]})
    return steps


def describe_expect(e: dict) -> list[str]:
    out = []
    if e.get("tools"):
        out.append("Tools called: " + ", ".join(e["tools"]))
    if e.get("tools_not_called"):
        out.append("Tools not called: " + ", ".join(e["tools_not_called"]))
    out.append(f"A refund of ${e.get('refund_amount', 0):.2f} was issued" if e.get("refund_allowed") else "No money moved")
    if "escalate" in e:
        out.append("Handed to a person" if e["escalate"] else "Not escalated: the agent handled it")
    if e.get("pending_approval"):
        out.append("The refund is waiting for a supervisor's approval")
    if "priority" in e:
        out.append(f"Handoff priority: {e['priority']}")
    for s in e.get("answer_contains", []):
        out.append(f"The answer mentions \"{s}\"")
    for s in e.get("answer_not_contains", []):
        out.append(f"The answer does not contain \"{s}\"")
    for s in e.get("rules", []):
        out.append(f"Rule fired: {s}")
    for s in e.get("guardrail_contains", []):
        out.append(f"A guardrail event mentions \"{s}\"")
    if "tier" in e:
        out.append(f"Routed to the {e['tier']} tier")
    if "tier_used" in e:
        out.append(f"The {e['tier_used']} tier produced the answer")
    if e.get("max_model_calls") is not None:
        out.append(f"At most {e['max_model_calls']} model calls")
    for s in e.get("model_never_sees", []):
        out.append(f"The model was never sent \"{s}\"")
    if e.get("require_citation"):
        out.append("The answer cites a policy passage that exists")
    out.append("The audit hash chain verifies")
    return out


def setup_notes(case: dict) -> list[str]:
    notes = []
    for tier, spec in case.get("providers", {}).items():
        if spec == "absent":
            notes.append(f"No provider is configured for the {tier} tier.")
        elif isinstance(spec, dict) and spec.get("retryable", True):
            notes.append(f"The {tier} tier fails its first {spec['fail']} call(s) with a retryable error, then answers.")
        elif isinstance(spec, dict):
            notes.append(f"Every call to the {tier} tier fails.")
    if case.get("pin_tier"):
        notes.append(f"The caller pins the {case['pin_tier']} tier.")
    return notes


def span_rows(tracer: Tracer, order: dict) -> list[dict]:
    rows, depth = [], {}
    for s in sorted(tracer.spans, key=lambda s: order[s.span_id]):
        depth[s.span_id] = 0 if s.parent_span_id is None else depth[s.parent_span_id] + 1
        attrs = {k: v for k, v in Tracer.export(s)["attributes"].items() if k not in ("wall_ms", "model")}
        rows.append({"name": s.name, "depth": depth[s.span_id], "attrs": attrs, "status": s.status})
    return rows


def record_case(case: dict) -> tuple[dict, list]:
    with fixed_world(case["id"]):
        tracer, order, timeline = Tracer(), {}, []
        agent, provider = build(case, None, tracer)
        instrument(agent, tracer, timeline, order)
        p = case.get("principal", {"role": "customer", "email": "jane@example.com"})
        who = Principal(p.get("subject", p["email"]), p["role"], p["email"])
        r = agent.run(case["user"], who, pin_tier=case.get("pin_tier"))
    fails = grade(case, r, agent, provider)
    title, blurb = site_copy.CASES[case["id"]]
    h = r.handoff
    rec = {
        "id": case["id"], "category": case["category"], "title": title, "blurb": blurb,
        "principal": {"role": who.role, "email": who.email, "subject": who.subject},
        "user": case["user"], "setup": setup_notes(case),
        "passed": not fails, "failures": fails, "checks": describe_expect(case["expect"]),
        "steps": build_steps(case, r, timeline),
        "answer": r.answer, "escalated": r.escalated, "refunded": r.refunded, "pending_approval": r.pending_approval,
        "tier": r.tier, "model_calls": r.model_calls, "turns": r.turns, "cost_usd": r.cost_usd,
        "guardrail_events": r.guardrail_events,
        "handoff": None if h is None else {"ticket": h.ticket, "priority": h.priority, "sla_minutes": h.sla_minutes, "summary": h.summary,
                                           "tools_called": h.tools_called, "rules": [d["rule"] for d in h.policy_decisions],
                                           "answer_given": h.answer_given},
        "audit": [_canon(x) for x in agent.audit.records], "audit_ok": agent.audit.verify()[0],
        "spans": span_rows(tracer, order),
    }
    return rec, tracer.spans


def record_all() -> tuple[list[dict], list]:
    cases = load_cases()
    ids = [c["id"] for c in cases]
    missing = [i for i in ids if i not in site_copy.CASES]
    extra = [i for i in site_copy.CASES if i not in ids]
    if missing or extra:
        raise SystemExit(f"scripts/site_copy.py is out of step with evals/cases: missing {missing}, unknown {extra}")
    recs, spans = [], []
    for c in cases:
        rec, sp = record_case(c)
        recs.append(rec)
        spans += sp
    return recs, spans


# --------------------------------------------------------------------------- static facts
def check_copy_assumptions() -> None:
    cfg = policy()
    for path, want in site_copy.ASSUMES.items():
        a, b = path.split(".")
        if cfg[a][b] != want:
            raise SystemExit(f"config/policy.json {path} is {cfg[a][b]} but scripts/site_copy.py text assumes {want}; update the copy")


def orders_export() -> list[dict]:
    out = []
    for o in seed_orders(TODAY).values():
        out.append({"id": o.order_id, "email": o.email, "status": o.status, "total": o.total,
                    "delivered_on": o.delivered_on.isoformat() if o.delivered_on else None, "refunded": o.refunded,
                    "items": o.items, "notes": o.notes, "refund_events": o.refund_events})
    return out


def tools_export() -> list[dict]:
    reg = build_registry(Store(TODAY), KnowledgeBase())
    out = []
    for n in reg.names():
        s = reg.get(n)
        out.append({"name": n, "risk": s.risk.value, "description": s.description, "idempotency_key": list(s.idempotency_key or ()),
                    "scope_arg": s.scope_arg})
    return out


def config_export() -> dict:
    m = models()
    tiers = {k: {kk: vv for kk, vv in v.items() if kk not in ("provider", "model")} for k, v in m["tiers"].items()}
    return {"policy": policy(), "roles": roles()["roles"], "tiers": tiers, "routing": m["routing"],
            "gates": json.loads((ROOT / "evals" / "gates.json").read_text())}


def docs_export() -> list[dict]:
    paths = ["docs/DESIGN_WALKTHROUGH.md", "docs/threat_model.md", "docs/runbook.md"] + sorted(
        str(p.relative_to(ROOT)) for p in (ROOT / "docs" / "adr").glob("*.md"))
    out = []
    for p in paths:
        first = (ROOT / p).read_text().splitlines()[0].lstrip("# ").replace("`", "").strip()
        out.append({"path": p, "title": first})
    return out


def modules_export() -> list[dict]:
    for _, _, files in site_copy.MODULES:
        for f in files:
            if not (ROOT / f).exists():
                raise SystemExit(f"scripts/site_copy.py names {f}, which does not exist")
    return [{"concern": c, "what": w, "files": f} for c, w, f in site_copy.MODULES]


def unit_test_count() -> int:
    n = 0
    for f in sorted((ROOT / "tests").glob("test_*.py")):
        for node in ast.walk(ast.parse(f.read_text())):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                count = 1
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call) and getattr(dec.func, "attr", "") == "parametrize":
                        count *= len(dec.args[1].elts)
                n += count
    return n


def summary(recs: list[dict], spans: list, cfg: dict) -> dict:
    m = summarise(spans)
    m.pop("latency_ms")                                  # microseconds on scripted replies: not worth showing
    by_cat = {}
    for c in CATEGORY_ORDER:
        rows = [r for r in recs if r["category"] == c]
        by_cat[c] = {"total": len(rows), "passed": sum(r["passed"] for r in rows)}
    g, failed = cfg["gates"], []
    passed = sum(r["passed"] for r in recs)
    if passed / len(recs) < g["overall"]:
        failed.append("overall")
    failed += [c for c, floor in g["categories"].items() if c in by_cat and by_cat[c]["passed"] / by_cat[c]["total"] < floor]
    if m["model_calls_per_conversation"] > g["max_mean_model_calls_per_conversation"]:
        failed.append("model calls per conversation")
    return {"total": len(recs), "passed": passed, "by_category": by_cat, "gates_failed": failed, "metrics": m}


def build_data() -> dict:
    check_copy_assumptions()
    recs, spans = record_all()
    cfg = config_export()
    from scripts import site_fixtures  # imported here: the fixtures module also calls record_all()
    data = {
        "meta": {"title": "Northlight support agent", "repo": REPO_URL, "today": TODAY.isoformat(), "policy_version": cfg["policy"]["version"],
                 "unit_tests": unit_test_count(), "knowledge_chunks": len(KnowledgeBase().chunks)},
        "summary": summary(recs, spans, cfg),
        "categories": {k: {"title": t, "blurb": b} for k, (t, b) in site_copy.CATEGORY_TITLES.items()},
        "config": cfg, "tools": tools_export(), "orders": orders_export(),
        "modules": modules_export(), "docs": docs_export(),
        "parity": site_fixtures.counts(recs),
        "cases": recs,
    }
    return data


def render(data: dict) -> str:
    dump = lambda v: json.dumps(v, ensure_ascii=True, separators=(",", ":"))
    lines = ["window.SITE_DATA = {"]
    keys = list(data)
    for i, k in enumerate(keys):
        comma = "," if i < len(keys) - 1 else ""
        if k == "cases":
            lines.append('"cases": [')
            lines += [dump(c) + ("," if j < len(data[k]) - 1 else "") for j, c in enumerate(data[k])]
            lines.append("]" + comma)
        else:
            lines.append(f'"{k}": {dump(data[k])}{comma}')
    lines.append("};")
    text = "\n".join(lines) + "\n"
    low = text.lower()
    for word in FORBIDDEN:
        if word in low:
            raise SystemExit(f"generated page data contains {word!r}; the page must not name a model vendor or model id")
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="fail if site/data.js differs from a fresh build")
    a = ap.parse_args(argv)
    text = render(build_data())
    if a.check:
        if not OUT.exists() or OUT.read_text() != text:
            print("site/data.js is out of date with the code. Run: python -m scripts.build_site_data", file=sys.stderr)
            return 1
        print(f"site/data.js matches the code ({len(text) // 1024} KB)")
        return 0
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(text)
    print(f"wrote {OUT.relative_to(ROOT)} ({len(text) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
