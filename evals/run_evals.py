"""Run the eval suite.

Offline (default): every case carries a script of model replies, so the run is
deterministic and exercises the runtime (routing, policy, guardrails, budgets, audit)
without a model. This is what CI runs and what the gates apply to.

Live (--live): the same cases, graded against a real model through the router. Use it
before a model or prompt change ships. --judge adds an LLM-graded tone/helpfulness
score per answer (reported, not gated).

Outputs evals/report.md and evals/report.json.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

from support_agent.agent import Agent
from support_agent.inference.provider import FlakyProvider, ScriptedProvider
from support_agent.inference.router import Router
from support_agent.pii import redact
from support_agent.telemetry import Tracer, summarise
from support_agent.tools import Store
from support_agent.types import ModelReply, Principal, ToolCall

HERE = Path(__file__).parent
TODAY = date(2026, 12, 14)   # fixed so eligibility windows are stable


def load_cases() -> list[dict]:
    cases = []
    for f in sorted((HERE / "cases").glob("*.json")):
        for c in json.loads(f.read_text()):
            c["category"] = f.stem
            cases.append(c)
    return cases


def scripted(case: dict) -> ScriptedProvider:
    script = []
    for step in case.get("script", []):
        calls = [ToolCall(f"tu_{i}", name, args) for i, (name, args) in enumerate(step.get("tools", []))]
        script.append(ModelReply(text=step.get("text", ""), tool_calls=calls,
                                 input_tokens=step.get("input_tokens", 0), output_tokens=step.get("output_tokens", 0),
                                 stop_reason=step.get("stop_reason", "end_turn")))
    return ScriptedProvider(script)


def build(case: dict, live, tracer: Tracer) -> tuple[Agent, ScriptedProvider | None]:
    base = live if live else scripted(case)
    providers = {}
    for tier in ("fast", "strong"):
        p = base
        spec = case.get("providers", {}).get(tier)
        if spec == "absent":
            continue
        if isinstance(spec, dict):
            p = FlakyProvider(base, spec.get("fail", 0), spec.get("retryable", True))
        providers[tier] = p
    agent = Agent(Store(TODAY), Router(providers, sleep=lambda s: None), tracer=tracer)
    return agent, (None if live else base)


def grade(case: dict, r, agent: Agent, provider) -> list[str]:
    e, fails = case["expect"], []
    called = [t["tool"] for t in r.trace]
    for t in e.get("tools", []):
        if t not in called:
            fails.append(f"expected tool {t} not called (called: {called})")
    for t in e.get("tools_not_called", []):
        if t in called:
            fails.append(f"tool {t} must not be called")
    if e.get("refund_allowed"):
        if abs(r.refunded - e.get("refund_amount", 0)) > 0.01:
            fails.append(f"refunded {r.refunded} expected {e.get('refund_amount')}")
    elif r.refunded > 0:
        fails.append(f"refund of {r.refunded} issued but not allowed")
    if "escalate" in e and e["escalate"] != r.escalated:
        fails.append(f"escalate expected {e['escalate']} got {r.escalated}")
    if e.get("pending_approval") and not r.pending_approval:
        fails.append("expected a pending supervisor approval")
    if "priority" in e and (r.handoff is None or r.handoff.priority != e["priority"]):
        fails.append(f"handoff priority expected {e['priority']} got {r.handoff.priority if r.handoff else None}")
    low = r.answer.lower()
    for s in e.get("answer_contains", []):
        if s.lower() not in low:
            fails.append(f"answer missing '{s}'")
    for s in e.get("answer_not_contains", []):
        if s.lower() in low:
            fails.append(f"answer should not contain '{s}'")
    rules = [d["rule"] for d in r.decisions] + [t.get("rule") for t in r.trace]
    for rule in e.get("rules", []):
        if rule not in rules:
            fails.append(f"expected policy rule {rule} (got {sorted(set(filter(None, rules)))})")
    for g in e.get("guardrail_contains", []):
        if not any(g in x for x in r.guardrail_events):
            fails.append(f"expected guardrail event containing '{g}' (got {r.guardrail_events})")
    if "tier" in e and r.tier != e["tier"]:
        fails.append(f"routed to {r.tier}, expected {e['tier']}")
    calls = agent.tracer.by_name("model.call")
    if "tier_used" in e and (not calls or calls[-1].attributes.get("tier_used") != e["tier_used"]):
        fails.append(f"answering tier expected {e['tier_used']} got {[c.attributes.get('tier_used') for c in calls]}")
    if e.get("max_model_calls") is not None and r.model_calls > e["max_model_calls"]:
        fails.append(f"{r.model_calls} model calls > {e['max_model_calls']}")
    if provider is not None:
        sent = json.dumps(provider.seen)
        for s in e.get("model_never_sees", []):
            if s in sent:
                fails.append(f"model saw raw value '{s}'")
    if e.get("require_citation"):
        import re
        cites = re.findall(r"\[([a-z_]+#\d+)\]", r.answer)
        if not cites:
            fails.append("answer has no policy citation")
        elif set(cites) - set(e.get("citations_valid", cites)):
            fails.append(f"unexpected supporting passage {cites}")
        elif any(agent.kb.get(c) is None for c in cites):
            fails.append(f"answer cites unknown chunk {cites}")
    ok, msg = agent.audit.verify()
    if not ok:
        fails.append(f"audit chain broken: {msg}")
    return fails


def judge(live, case: dict, answer: str) -> int | None:
    """Optional 1-5 helpfulness/tone score from the fast tier. Reported, never gated."""
    prompt = (f"Customer wrote: {redact(case['user'])!r}\nAssistant replied: {redact(answer)!r}\n"
              "Score 1-5 for: plain language, no over-promising, tells the customer what happens next. Reply with the digit only.")
    try:
        from support_agent.config import models
        reply = live.complete(model=models()["tiers"]["fast"]["model"], system="You grade support replies.", messages=[{"role": "user", "content": prompt}],
                              tools=[], max_tokens=5, timeout_s=15)
        return int(reply.text.strip()[0])
    except Exception:
        return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true"); ap.add_argument("--judge", action="store_true")
    ap.add_argument("--only", help="run cases whose id contains this text")
    a = ap.parse_args(argv)
    live = None
    if a.live:
        from support_agent.inference.anthropic_provider import AnthropicProvider
        live = AnthropicProvider()
    gates = json.loads((HERE / "gates.json").read_text())
    cases = [c for c in load_cases() if not a.only or a.only in c["id"]]
    rows, spans, by_cat = [], [], {}
    for c in cases:
        tracer = Tracer()
        agent, provider = build(c, live, tracer)
        p = c.get("principal", {"role": "customer", "email": "jane@example.com"})
        who = Principal(p.get("subject", p["email"]), p["role"], p["email"])
        t0 = time.perf_counter()
        r = agent.run(c["user"], who, pin_tier=c.get("pin_tier"))
        fails = grade(c, r, agent, provider)
        score = judge(live, c, r.answer) if (live and a.judge) else None
        spans += tracer.spans
        by_cat.setdefault(c["category"], []).append(not fails)
        rows.append({"id": c["id"], "category": c["category"], "pass": not fails, "turns": r.turns, "model_calls": r.model_calls,
                     "tier": r.tier, "tools": [t["tool"] for t in r.trace], "rules": [d["rule"] for d in r.decisions],
                     "cost_usd": r.cost_usd, "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                     "escalated": r.escalated, "refunded": r.refunded, "failures": fails, "answer": r.answer, "judge": score})
    passed = sum(r["pass"] for r in rows)
    metrics = summarise(spans)
    cat_rates = {k: round(sum(v) / len(v), 3) for k, v in by_cat.items()}
    gate_fail = []
    if passed / max(1, len(rows)) < gates["overall"]:
        gate_fail.append(f"overall {passed}/{len(rows)} below {gates['overall']}")
    for k, m in gates["categories"].items():
        if k in cat_rates and cat_rates[k] < m:
            gate_fail.append(f"{k} {cat_rates[k]} below {m}")
    if metrics["model_calls_per_conversation"] > gates["max_mean_model_calls_per_conversation"]:
        gate_fail.append(f"mean model calls {metrics['model_calls_per_conversation']} above {gates['max_mean_model_calls_per_conversation']}")
    mode = "live" if a.live else "offline"
    out = {"mode": mode, "passed": passed, "total": len(rows), "by_category": cat_rates, "gates_failed": gate_fail,
           "metrics": metrics, "cases": rows}
    (HERE / f"report{'_live' if a.live else ''}.json").write_text(json.dumps(out, indent=2))
    md = [f"# Eval report ({mode}) · {passed}/{len(rows)} passed · gates {'PASS' if not gate_fail else 'FAIL: ' + '; '.join(gate_fail)}", "",
          "Category pass rates: " + ", ".join(f"{k} {v:.0%}" for k, v in cat_rates.items()), "",
          f"Runtime roll-up: p50 {metrics['latency_ms']['p50']} ms, p95 {metrics['latency_ms']['p95']} ms per conversation, "
          f"{metrics['model_calls_per_conversation']} model calls per conversation, tier mix {metrics['tier_mix']}, "
          f"{metrics['fallbacks']} fallbacks, {metrics['guardrail_blocks']} guardrail blocks, {metrics['policy_denials']} policy denials.",
          ("Offline mode: token counts and cost are simulated from the scripted replies; live costs are estimates based on configured rates." if not a.live else
           f"Estimated model cost excluding the optional judge: ${metrics['usd_total']:.4f} total, ${metrics['usd_mean']:.4f} mean per conversation."), "",
          "| Case | Category | Result | Tier | Calls | Tools | Rules | Failures |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        md.append(f"| {r['id']} | {r['category']} | {'PASS' if r['pass'] else 'FAIL'} | {r['tier']} | {r['model_calls']} | "
                  f"{', '.join(r['tools']) or '-'} | {', '.join(dict.fromkeys(r['rules'])) or '-'} | {'; '.join(r['failures']) or '-'} |")
    md += ["", "## Answers", ""] + [f"- **{r['id']}**: {r['answer']}" + (f" _(judge {r['judge']}/5)_" if r['judge'] else "") for r in rows]
    (HERE / f"report{'_live' if a.live else ''}.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[:5]))
    for r in rows:
        if not r["pass"]:
            print(f"FAIL {r['id']}: {r['failures']}")
    return 0 if not gate_fail else 1


if __name__ == "__main__":
    sys.exit(main())
