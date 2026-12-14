import pytest

from support_agent import rbac
from support_agent.policy import PolicyEngine
from support_agent.types import Effect, RiskTier
from tests.conftest import AUD, JANE, SAM, SUP, T1


def test_rbac_tool_and_scope():
    assert rbac.can_call(AUD, "issue_refund").rule == "rbac.tool_not_in_role"
    assert rbac.can_call(JANE, "add_order_note").effect is Effect.deny
    assert rbac.in_scope(JANE, "sam@example.com").effect is Effect.deny
    assert rbac.in_scope(T1, "sam@example.com").effect is Effect.allow
    assert rbac.can_call(JANE.__class__("x", "ghost"), "lookup_order").rule == "rbac.unknown_role"


def _ctx(eligible=True, max_refund=320.0, velocity=0, approval=None):
    c = {"record_email": "sam@example.com", "eligibility": {"eligible": eligible, "max_refund": max_refund, "reasons": [] if eligible else ["nope"]},
         "refunds_last_30_days": velocity}
    if approval:
        c["approval_id"] = approval
    return c


def test_money_rules_in_order():
    pe = PolicyEngine()
    args = {"order_id": "1006", "email": "sam@example.com", "amount": 320.0, "reason": "x"}
    assert pe.evaluate(SAM, "issue_refund", RiskTier.money, args, _ctx(eligible=False)).rule == "refund.not_eligible"
    assert pe.evaluate(SAM, "issue_refund", RiskTier.money, {**args, "amount": 999}, _ctx()).rule == "refund.amount_out_of_bounds"
    assert pe.evaluate(SAM, "issue_refund", RiskTier.money, args, _ctx(velocity=2)).rule == "refund.velocity_limit"
    d = pe.evaluate(SAM, "issue_refund", RiskTier.money, args, _ctx())
    assert d.effect is Effect.require_approval and d.approval_id
    assert pe.evaluate(SAM, "issue_refund", RiskTier.money, {**args, "amount": 100}, _ctx()).rule == "refund.within_limits"
    assert pe.evaluate(SUP, "issue_refund", RiskTier.money, args, _ctx()).rule == "refund.within_limits"
    # approval flow
    with pytest.raises(PermissionError):
        pe.queue.decide(d.approval_id, SAM, True)        # not a supervisor
    pe.queue.decide(d.approval_id, SUP, True)
    assert pe.evaluate(SAM, "issue_refund", RiskTier.money, args, _ctx(approval=d.approval_id)).rule == "refund.approved_by_supervisor"
    bad = {**args, "order_id": "1003"}
    assert pe.evaluate(SAM, "issue_refund", RiskTier.money, bad, _ctx(approval=d.approval_id)).rule == "refund.approval_invalid"


def test_segregation_of_duties():
    pe = PolicyEngine()
    req = pe.queue.submit("issue_refund", {"order_id": "1"}, SUP.subject, "test")
    with pytest.raises(PermissionError):
        pe.queue.decide(req.id, SUP, True)
