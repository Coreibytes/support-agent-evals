"""Record a damaged-order pilot using real local tools and scripted model turns.

Each branch starts from a fresh synthetic ledger. A supervisor decision alone
does not issue money. The approved and declined branches both exercise a
follow-up tool call, so the effects shown in the demo come from the policy
engine, not from the choice of a button.
"""
from __future__ import annotations

import argparse
import json
import re

from evals.run_evals import TODAY
from scripts.build_site_data import fixed_world
from support_agent.agent import Agent
from support_agent.config import ROOT
from support_agent.inference.provider import ScriptedProvider
from support_agent.inference.router import Router
from support_agent.knowledge import KnowledgeBase
from support_agent.pii import Vault
from support_agent.tools import Store
from support_agent.types import ModelReply, Principal, ToolCall

OUT = ROOT / "site" / "refund-case.js"
QUERY = "damaged item refund supervisor approval window 30 days"
CUSTOMER = Principal("customer-01", "customer", "sam@example.com")
SUPERVISOR = Principal("reviewer-01", "supervisor")
ORDER = "1006"
REQUEST = "My standing desk converter arrived damaged. Can I get a refund for order 1006?"


class RecordedSearch(KnowledgeBase):
    """Retain the actual rankings used by search_policy for display."""

    def search(self, query, k=3):
        hits = super().search(query, k)
        self.passages = [{"id": c.id, "heading": c.heading, "text": c.text, "score": round(score, 4)}
                         for c, score in hits]
        return hits


def _tool(name, **args):
    return ModelReply(stop_reason="tool_use", tool_calls=[ToolCall(f"call-{name}", name, args)])


def run_branch(status: str) -> tuple[dict, dict]:
    store = Store(TODAY)
    order = store.get(ORDER)
    partial = status == "partial"
    amount = 200.0 if partial else order.total
    request = REQUEST if not partial else "I agreed to a $200 partial refund for the damaged item on order 1006. Can you process it?"
    identity = {"order_id": ORDER, "email": Vault().token("email", CUSTOMER.email)}
    action = {**identity, "amount": amount, "reason": "Arrived damaged"}
    price = f"${amount:,.2f}".removesuffix(".00")
    # Keep the citations in the checked response. The demo shows them separately from Sam's message.
    answer = "I’m sorry your desk converter arrived damaged, Sam. " + (
        f"We’ve issued the {price} partial refund you requested for order #{ORDER} [returns_policy#2]."
        if partial else
        f"I’ve asked a supervisor to review your {price} refund request [returns_policy#2] [returns_policy#1]. "
        "We haven’t issued the refund yet."
    )
    provider = ScriptedProvider([
        _tool("lookup_order", **identity),
        _tool("search_policy", query=QUERY),
        _tool("check_refund_eligibility", **identity),
        _tool("issue_refund", **action),
        ModelReply(text=answer),
    ])
    kb = RecordedSearch()
    agent = Agent(store, Router({"fast": provider, "strong": provider}), kb=kb)
    first = agent.run(f"{request} {CUSTOMER.email}", CUSTOMER)
    turns = [first]
    hits = first.trace[1]["result"]["results"]
    if [h["id"] for h in hits] != [p["id"] for p in kb.passages]:
        raise ValueError("Recorded policy evidence does not match the returned tool results")
    citations = re.findall(r"\[([\w-]+#\d+)\]", first.answer)
    if not citations or set(citations) - {h["id"] for h in hits}:
        raise ValueError("Missing or unsupported citation in the scripted answer")

    if status in {"approved", "rejected"}:
        decision = agent.approve(first.pending_approval, SUPERVISOR, approve=status == "approved")
        if decision.status != status or order.refunded:
            raise ValueError("Review must record the decision without issuing a refund")
        provider.script.append(_tool("issue_refund", **action, approval_id=decision.id))
        if status == "approved":
            provider.script.append(ModelReply(
                text=f"Thanks for waiting, Sam. Your request was approved, and we’ve issued your {price} refund for order #{ORDER}."
            ))
        else:
            provider.script += [
                _tool("escalate_to_human", summary="Supervisor declined the refund. Please follow up.", customer_email=identity["email"]),
                ModelReply(text=f"I’m sorry, Sam. Our supervisor declined your {price} refund request. "
                                "I’ve asked our support team to follow up with you about your options."),
            ]
        turns.append(agent.run(f"Any update on my refund? {CUSTOMER.email}", CUSTOMER, conversation_id=first.conversation_id))

    trace = [d for turn in turns for d in turn.decisions]
    rule = next(d["rule"] for d in reversed(trace) if d["tool"] == "issue_refund")
    fields = ("event", "tool", "rule", "status", "amount", "policy_version", "effect", "tier")
    events = [{k: e[k] for k in fields if k in e} for e in agent.audit.events()]
    verified, _ = agent.audit.verify()
    if not verified or any(turn.guardrail_events for turn in turns):
        raise ValueError("Audit or guardrail check failed")
    if sum(turn.refunded for turn in turns) != order.refunded:
        raise ValueError("Refund totals do not match the ledger")
    shared = {
        "order": {"id": ORDER, "item": order.items[0], "total": order.total, "status": order.status,
                  "daysSinceDelivery": (store.today - order.delivered_on).days},
        "threshold": store.cfg["supervisor_approval_above_usd"],
        "policyVersion": agent.audit.events("policy.decision")[0]["policy_version"],
        "query": QUERY, "passages": kb.passages, "request": REQUEST,
        "eligible": first.trace[2]["result"]["eligible"], "maxRefund": first.trace[2]["result"]["max_refund"],
    }
    branch = {
        "amount": amount, "refunded": order.refunded, "rule": rule, "status": status,
        "request": request, "answer": turns[-1].answer, "sourceIds": citations, "trace": trace, "events": events,
        "auditVerified": verified, "modelCalls": sum(turn.model_calls for turn in turns),
        "estimatedCostUsd": round(sum(turn.cost_usd for turn in turns), 6),
    }
    return shared, branch


def build():
    branches = {}
    for status in ("pending", "approved", "rejected", "partial"):
        with fixed_world("damaged-order"):
            shared, branches[status] = run_branch(status)
    return {**shared, "branches": branches}


def render():
    data = json.dumps(build(), ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
    return "// Generated by python -m scripts.build_refund_case. Scripted model, local tools.\nwindow.REFUND_CASE = " + data + ";\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = render()
    if args.check:
        if not OUT.exists() or OUT.read_text() != content:
            raise SystemExit("Stale refund replay. Run python -m scripts.build_refund_case")
    else:
        OUT.write_text(content)
    print("Checked refund case" if args.check else "Wrote site/refund-case.js")
