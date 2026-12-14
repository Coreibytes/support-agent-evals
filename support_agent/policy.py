"""Policy engine: the single place that says whether an action may happen.

Rules are evaluated in order and the first match wins. Every decision names its rule id,
so the audit log can answer "why did the bot do that" months later. Money-moving actions
above the supervisor threshold return `require_approval`, which parks the request in the
approval queue for a human with the `approve_request` permission.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

from . import rbac
from .config import policy
from .types import Decision, Effect, Principal, RiskTier


@dataclass
class ApprovalRequest:
    id: str
    tool: str
    args: dict
    requested_by: str
    reason: str
    status: str = "pending"          # pending, approved, rejected
    decided_by: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


class ApprovalQueue:
    def __init__(self):
        self.items: dict[str, ApprovalRequest] = {}

    def submit(self, tool: str, args: dict, requested_by: str, reason: str) -> ApprovalRequest:
        req = ApprovalRequest(f"APR-{uuid.uuid4().hex[:8]}", tool, args, requested_by, reason)
        self.items[req.id] = req
        return req

    def decide(self, approval_id: str, approver: Principal, approve: bool) -> ApprovalRequest:
        req = self.items[approval_id]
        if not rbac.can_call(approver, "approve_request").allowed:
            raise PermissionError("approver lacks approve_request")
        if approver.subject == req.requested_by:
            raise PermissionError("segregation of duties: requester cannot approve own request")
        req.status = "approved" if approve else "rejected"
        req.decided_by = approver.subject
        return req

    def pending(self) -> list[ApprovalRequest]:
        return [r for r in self.items.values() if r.status == "pending"]


class PolicyEngine:
    def __init__(self, queue: ApprovalQueue | None = None):
        self.queue = queue or ApprovalQueue()
        self.cfg = policy()

    def evaluate(self, principal: Principal, tool: str, risk: RiskTier, args: dict,
                 context: dict) -> Decision:
        """context carries facts the tool layer already established (eligibility, scope owner)."""
        d = rbac.can_call(principal, tool)
        if not d.allowed:
            return d
        owner = context.get("record_email")
        if owner is not None:
            d = rbac.in_scope(principal, owner)
            if not d.allowed:
                return d
        if risk is RiskTier.money:
            return self._money_rules(principal, tool, args, context)
        return Decision(Effect.allow, "policy.default_allow")

    def _money_rules(self, principal: Principal, tool: str, args: dict, context: dict) -> Decision:
        r = self.cfg["refund"]
        amount = float(args.get("amount", 0) or 0)
        elig = context.get("eligibility") or {}
        if not elig.get("eligible"):
            return Decision(Effect.deny, "refund.not_eligible", "; ".join(elig.get("reasons", ["not eligible"])))
        if amount <= 0 or amount > elig.get("max_refund", 0) + 1e-9:
            return Decision(Effect.deny, "refund.amount_out_of_bounds",
                            f"amount must be between 0 and {elig.get('max_refund', 0):.2f}")
        if context.get("refunds_last_30_days", 0) >= r["max_refunds_per_customer_per_30_days"]:
            return Decision(Effect.deny, "refund.velocity_limit", "customer hit the refund velocity limit; escalate")
        if amount > r["supervisor_approval_above_usd"] and principal.role != "supervisor":
            if context.get("approval_id"):
                req = self.queue.items.get(context["approval_id"])
                if req and req.status == "approved" and req.tool == tool and req.args.get("order_id") == args.get("order_id"):
                    return Decision(Effect.allow, "refund.approved_by_supervisor", approval_id=req.id)
                return Decision(Effect.deny, "refund.approval_invalid", "approval id is unknown, rejected or for another order")
            req = self.queue.submit(tool, args, principal.subject,
                                    f"refund {amount:.2f} exceeds self-approval limit {r['supervisor_approval_above_usd']:.2f}")
            return Decision(Effect.require_approval, "refund.needs_supervisor", req.reason, approval_id=req.id)
        return Decision(Effect.allow, "refund.within_limits")
