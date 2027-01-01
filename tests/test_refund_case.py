import pytest

from scripts.build_refund_case import OUT, build, render
from support_agent.config import policy
from support_agent.knowledge import KnowledgeBase
from support_agent.policy import PolicyEngine
from support_agent.types import Effect, RiskTier
from tests.conftest import SAM, SUP, T1


def test_replay_is_current_reproducible_and_deidentified(monkeypatch):
    recording = render()
    monkeypatch.setenv("PII_HMAC_KEY", "private-test-key")
    assert render() == recording == OUT.read_text()
    assert "@" not in recording and "<email:" not in recording and "APR-" not in recording
    assert "private-test-key" not in recording


def test_replay_supports_policy_claims_and_stops_before_payment():
    case = build()
    hits = KnowledgeBase().search(case["query"])
    assert [(c["id"], c["score"]) for c in case["passages"]] == [(c.id, round(score, 4)) for c, score in hits]
    pending = case["branches"]["pending"]
    assert [d["tool"] for d in pending["trace"]] == ["lookup_order", "search_policy", "check_refund_eligibility", "issue_refund"]
    assert "[returns_policy#2]" in pending["answer"] and "[returns_policy#1]" in pending["answer"]
    assert case["eligible"] and case["maxRefund"] == case["order"]["total"] == 320
    assert pending["amount"] > case["threshold"] == 250
    assert pending["refunded"] == 0 and pending["rule"] == "refund.needs_supervisor"
    assert pending["trace"][-1]["effect"] == "require_approval"


def test_real_ledger_and_audit_for_each_branch():
    branches = build()["branches"]
    for status, branch in branches.items():
        assert branch["auditVerified"] and branch["modelCalls"] > 0
        events = branch["events"]
        decisions = [e for e in events if e["event"] == "policy.decision"]
        assert all(d["policy_version"] == policy()["version"] for d in decisions)
        payments = [e["amount"] for e in events if e["event"] == "money.moved"]
        assert payments == {"pending": [], "rejected": [], "partial": [200], "approved": [320]}[status]
        assert branch["refunded"] == sum(payments)
        if status in {"approved", "rejected"}:
            assert events[:len(branches["pending"]["events"])] == branches["pending"]["events"]
            decision = events[len(branches["pending"]["events"])]
            assert decision["event"] == "approval.decided" and decision["status"] == status
    assert branches["approved"]["rule"] == "refund.approved_by_supervisor"
    assert branches["rejected"]["rule"] == "refund.approval_invalid"
    assert branches["partial"]["rule"] == "refund.within_limits"


def test_only_original_amount_order_and_requester_may_use_an_approval():
    engine = PolicyEngine()
    args = {"order_id": "1006", "amount": 320, "email": SAM.email}
    context = {"eligibility": {"eligible": True, "max_refund": 320}, "record_email": SAM.email}

    def decide(caller=SAM, **overrides):
        return engine.evaluate(caller, "issue_refund", RiskTier.money, {**args, **overrides}, context)

    first = engine.evaluate(SAM, "issue_refund", RiskTier.money, args, context)
    context["approval_id"] = first.approval_id
    assert decide().effect is Effect.deny
    engine.queue.decide(first.approval_id, SUP, True)
    assert decide().effect is Effect.allow
    assert decide(order_id="1003").effect is Effect.deny
    assert decide(T1).effect is Effect.deny
    assert decide(amount=200).effect is Effect.deny
    args["amount"] = 310
    assert decide().effect is Effect.deny  # a caller can't update the saved snapshot by mutating its arguments


def test_approval_decision_is_final():
    for approved in (True, False):
        q = PolicyEngine().queue
        req = q.submit("issue_refund", {"order_id": "1006", "amount": 320}, SAM.subject, "test")
        q.decide(req.id, SUP, approved)
        with pytest.raises(ValueError, match="already been decided"):
            q.decide(req.id, SUP, not approved)
        assert req.status == ("approved" if approved else "rejected")
