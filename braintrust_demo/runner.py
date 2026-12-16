"""One place that turns an eval case into an agent run, shared by the eval task and the tests."""
from __future__ import annotations

import json

from evals.run_evals import TODAY, build, load_cases  # noqa: F401  (TODAY re-exported)
from support_agent.telemetry import Tracer
from support_agent.types import Principal

DEFAULT_PRINCIPAL = {"role": "customer", "email": "jane@example.com"}


def case_input(case: dict) -> dict:
    """What the task receives: everything except the expectations (those are `expected`)."""
    return {k: v for k, v in case.items() if k not in ("expect", "category")}


def principal_of(case: dict) -> Principal:
    p = case.get("principal", DEFAULT_PRINCIPAL)
    return Principal(p.get("subject", p["email"]), p["role"], p["email"])


def run_case(case: dict, live=None):
    """Run one conversation. Returns (result, agent, provider, tracer)."""
    tracer = Tracer()
    agent, provider = build(case, live, tracer)
    result = agent.run(case["user"], principal_of(case), pin_tier=case.get("pin_tier"))
    return result, agent, provider, tracer


def observe(case: dict, live=None) -> tuple[dict, Tracer]:
    """Run a case and return a JSON-serialisable observation of what the agent did.

    This is the eval *task* output. Scoring is deliberately not done here: the scorers
    judge this observation against the case's expectations, so a scorer can change
    without re-running the agent.
    """
    import re

    r, agent, provider, tracer = run_case(case, live)
    calls = tracer.by_name("model.call")
    cites = re.findall(r"\[([a-z_]+#\d+)\]", r.answer)
    ok, msg = agent.audit.verify()
    obs = {
        "answer": r.answer,
        "refunded": r.refunded,
        "escalated": r.escalated,
        "pending_approval": bool(r.pending_approval),
        "priority": r.handoff.priority if r.handoff else None,
        "tools": [t["tool"] for t in r.trace],
        "rules": sorted({x for x in [d["rule"] for d in r.decisions] + [t.get("rule") for t in r.trace] if x}),
        "guardrail_events": list(r.guardrail_events),
        "tier": r.tier,
        "answering_tier": calls[-1].attributes.get("tier_used") if calls else None,
        "model_calls": r.model_calls,
        "turns": r.turns,
        "cost_usd": r.cost_usd,
        "citations": cites,
        "unknown_citations": [c for c in cites if agent.kb.get(c) is None],
        "audit_ok": ok,
        "audit_message": msg,
        # What the model was actually sent (already pseudonymised). None in live mode.
        "model_context": json.dumps(provider.seen) if provider is not None else None,
    }
    return obs, tracer
