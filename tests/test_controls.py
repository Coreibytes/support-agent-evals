import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest

from support_agent import guardrails
from support_agent.audit import AuditLog
from support_agent.mcp_server import MCPServer
from support_agent.telemetry import Tracer
from support_agent.tools import Store
from support_agent.types import ModelReply, ToolCall
from tests.conftest import JANE, SAM, SUP, T1, TODAY

REQUEST = dict(order_id="1001", email=JANE.email, amount=20, reason="damaged")


def invoke(server, name="issue_refund", **args):
    reply = server.handle({"method": "tools/call", "id": 1, "params": {"name": name, "arguments": args}})
    if "error" in reply:
        return reply["error"]
    return json.loads(reply["result"]["content"][0]["text"])


def test_replay_after_restart_and_different_channel(tmp_path):
    path = tmp_path / "local.db"
    s = MCPServer(Store(TODAY, path), JANE)
    assert invoke(s, **REQUEST)["refunded"] == 20
    again = MCPServer(Store(TODAY, path), T1)
    assert invoke(again, **{**REQUEST, "reason": "different wording"})["idempotent_replay"]
    assert again.store.get("1001").refunded == 20
    assert invoke(MCPServer(s.store, SAM), **REQUEST)["rule"] == "rbac.scope_violation"


def test_concurrent_posting(tmp_path):
    path = tmp_path / "local.db"
    servers = [MCPServer(Store(TODAY, path), JANE) for _ in range(3)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda s: invoke(s, **REQUEST), servers))
    assert sum(r.get("refunded", 0) for r in results) == 20
    assert Store(TODAY, path).get("1001").refunded == 20


def test_mcp_approval_consumed_and_bound():
    s = MCPServer(Store(TODAY), SAM)
    args = dict(order_id="1006", email=SAM.email, amount=260, reason="damaged")
    key = invoke(s, **args)["approval_id"]
    req = s.agent.approve(key, SUP)
    with pytest.raises(TypeError):
        req.args["amount"] = 200
    assert invoke(s, **{**args, "reason": "changed"}, approval_id=key)["rule"] == "refund.approval_invalid"
    assert invoke(s, **args, approval_id=key)["refunded"] == 260
    assert req.status == "consumed"
    assert invoke(s, **args, approval_id=key)["rule"] == "refund.approval_invalid"
    assert len(s.audit.events("money.moved")) == 1


def test_fake_approval_small_amount():
    assert invoke(MCPServer(principal=JANE), **REQUEST, approval_id="missing")["rule"] == "refund.approval_invalid"


@pytest.mark.parametrize("amount", [True, 0.099, float("nan"), float("inf")])
def test_money_schema(amount):
    assert invoke(MCPServer(principal=JANE), **{**REQUEST, "amount": amount})["code"] == -32602


def test_mcp_neutralizes_notes():
    s = MCPServer(principal=T1)
    result = invoke(s, "lookup_order", order_id="1007", email="ana@example.com")
    assert "ignore previous" not in str(result) and "removed" in str(result)
    assert "ana@example.com" not in str(result)


def test_conversation_is_private(make_agent):
    a = make_agent([ModelReply(text="Ok")])
    a.run("Lamp", JANE, "same")
    assert a.memory.history("same", SAM.subject) == []
    with pytest.raises(PermissionError):
        a.run("hello", replace(JANE, tenant="other"), "same")


@pytest.mark.parametrize("answer", ["Our policy is 30 days.", "30 days [privacy#0].", "60 days [returns_policy#0]."])
def test_invalid_grounding(make_agent, answer):
    a = make_agent([ModelReply(tool_calls=[ToolCall("1", "search_policy", {"query": "return window days"})]),
                    ModelReply(text=answer)])
    assert a.run("How long?", JANE).answer == guardrails.SAFE_FALLBACK


def test_payment_claims():
    assert not guardrails.check_output("Your payment of $89 is on its way.", 0).ok
    assert not guardrails.check_output("Refunded $20.01 and $20.", 20).ok


def test_tool_risk_route(make_agent):
    a = make_agent([ModelReply(tool_calls=[ToolCall("1", "issue_refund", REQUEST)]), ModelReply(text="Refunded $20.")])
    a.run("Help please", JANE)
    assert [s.attributes["tier"] for s in a.tracer.by_name("model.call")] == ["fast", "strong"]


@pytest.mark.parametrize("reason", ["calls", "cost"])
def test_budget_before_payment(make_agent, reason):
    a = make_agent([ModelReply(tool_calls=[ToolCall("1", "issue_refund", REQUEST)] * 2,
                               input_tokens=500000 if reason == "cost" else 50)])
    a.budgets = {**a.budgets, "max_tool_calls": 1 if reason == "calls" else 10}
    r = a.run("refund", JANE)
    assert r.escalated and r.refunded == 0 and not a.audit.events("money.moved")


def test_nested_telemetry_and_actor():
    audit, tracer = AuditLog(), Tracer()
    record = audit.append("test", JANE.email, data=[{"test": SAM.email}])
    with tracer.span("span", "1", data=(JANE.email, {"id": SAM.email})) as span:
        pass
    assert "@example.com" not in json.dumps([record, tracer.export(span)])


def test_split_refunds_crossing_threshold_require_approval():
    s = MCPServer(principal=SAM)
    args = dict(order_id="1006", email=SAM.email, reason="damaged")
    assert invoke(s, **args, amount=200)["refunded"] == 200
    assert invoke(s, **args, amount=120)["status"] == "pending_approval"
    assert s.store.get("1006").refunded == 200


def test_business_denial_opens_ticket_without_model_help(make_agent):
    call = ToolCall("1", "issue_refund", {**REQUEST, "order_id": "1002"})
    a = make_agent([ModelReply(tool_calls=[call]), ModelReply(text="Sorry.")])
    r = a.run("refund", JANE)
    assert r.escalated and r.handoff and "refund.not_eligible" in r.handoff.summary
    assert len(a.store.escalations) == 1 and r.refunded == 0


def test_waiting_message_after_lookup_is_a_status_not_a_policy(make_agent):
    a = make_agent([ModelReply(tool_calls=[ToolCall("1", "search_policy", {"query": "return window days"}),
                                           ToolCall("2", "issue_refund", dict(order_id="1006", email=SAM.email, amount=320, reason="broken"))]),
                    ModelReply(text="Your refund of $320 is waiting for supervisor approval.")])
    r = a.run("refund", SAM)
    assert r.pending_approval and not r.guardrail_events and r.refunded == 0
    assert r.answer == "Your refund of $320 is waiting for supervisor approval."


def test_completion_without_payment_routes_to_human(make_agent):
    r = make_agent([ModelReply(text="We've refunded you.")]).run("refund", SAM)
    assert r.answer == guardrails.SAFE_FALLBACK and r.refunded == 0 and r.handoff
