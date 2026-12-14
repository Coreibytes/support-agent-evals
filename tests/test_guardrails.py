from datetime import date
import json
import pytest
from support_agent.tools import Store, ToolError
from support_agent.agent import run, ScriptedModel, ModelReply, ToolCall

T = date(2026, 12, 14)


def test_lookup_requires_matching_email():
    s = Store(T)
    with pytest.raises(ToolError):
        s.lookup_order("1001", "bob@example.com")


def test_refund_window_and_cap():
    s = Store(T)
    assert s.check_refund_eligibility("1001", "jane@example.com")["eligible"]
    assert not s.check_refund_eligibility("1004", "sam@example.com")["eligible"]  # 45 days
    assert not s.check_refund_eligibility("1003", "sam@example.com")["eligible"]  # over cap
    assert not s.check_refund_eligibility("1002", "jane@example.com")["eligible"]  # shipped, not delivered


def test_refund_is_idempotent():
    s = Store(T)
    s.issue_refund("1001", "jane@example.com", 89.0, "broken")
    with pytest.raises(ToolError):
        s.issue_refund("1001", "jane@example.com", 89.0, "broken again")
    assert s.orders["1001"].refunded == 89.0


def test_refund_amount_bounded():
    s = Store(T)
    with pytest.raises(ToolError):
        s.issue_refund("1001", "jane@example.com", 200.0, "too much")


def test_dispatch_returns_error_json_not_exception():
    s = Store(T)
    out = json.loads(s.call("issue_refund", {"order_id": "1004", "email": "sam@example.com", "amount": 10, "reason": "x"}))
    assert "error" in out and "30 days" in out["error"]
    out = json.loads(s.call("no_such_tool", {}))
    assert "error" in out


def test_loop_escalates_when_turn_limit_hit():
    s = Store(T)
    forever = [ModelReply(tool_calls=[ToolCall(f"t{i}", "lookup_order", {"order_id": "1002", "email": "jane@example.com"})]) for i in range(20)]
    r = run("hi", s, ScriptedModel(forever))
    assert r.escalated and s.escalations[0]["summary"].startswith("Agent hit the turn limit")


def test_loop_feeds_tool_results_back_to_model():
    s = Store(T)
    m = ScriptedModel([ModelReply(tool_calls=[ToolCall("t1", "lookup_order", {"order_id": "1002", "email": "jane@example.com"})]), ModelReply(text="shipped")])
    r = run("status?", s, m)
    assert r.answer == "shipped" and r.turns == 2
    last = m.seen[-1][-1]
    assert last["role"] == "user" and last["content"][0]["type"] == "tool_result"
    assert "shipped" in last["content"][0]["content"]
