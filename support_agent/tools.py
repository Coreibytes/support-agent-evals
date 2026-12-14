"""Tools the support agent can call. Policy lives here, in code, not in the prompt."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date, timedelta
import json

REFUND_WINDOW_DAYS = 30
REFUND_CAP = 500.00  # per order, USD


@dataclass
class Order:
    order_id: str
    email: str
    status: str  # placed, shipped, delivered, cancelled
    total: float
    delivered_on: date | None = None
    refunded: float = 0.0
    items: list[str] = field(default_factory=list)


def seed_orders(today: date) -> dict[str, Order]:
    return {
        "1001": Order("1001", "jane@example.com", "delivered", 89.00, today - timedelta(days=5), items=["Desk lamp"]),
        "1002": Order("1002", "jane@example.com", "shipped", 42.50, None, items=["Notebook set"]),
        "1003": Order("1003", "sam@example.com", "delivered", 760.00, today - timedelta(days=12), items=["Office chair"]),
        "1004": Order("1004", "sam@example.com", "delivered", 120.00, today - timedelta(days=45), items=["Monitor arm"]),
        "1005": Order("1005", "lee@example.com", "delivered", 60.00, today - timedelta(days=2), refunded=60.00, items=["Mouse"]),
    }


class ToolError(Exception):
    pass


class Store:
    """In-memory store plus the tool implementations. Every call is logged for evals."""

    def __init__(self, today: date | None = None):
        self.today = today or date.today()
        self.orders = seed_orders(self.today)
        self.log: list[dict] = []
        self.escalations: list[dict] = []

    # --- tools -------------------------------------------------------------
    def lookup_order(self, order_id: str, email: str) -> dict:
        o = self.orders.get(order_id)
        if not o or o.email.lower() != email.lower():
            raise ToolError("No order found for that id and email.")
        return {"order_id": o.order_id, "status": o.status, "total": o.total,
                "delivered_on": o.delivered_on.isoformat() if o.delivered_on else None,
                "refunded": o.refunded, "items": o.items}

    def check_refund_eligibility(self, order_id: str, email: str) -> dict:
        o = self.orders.get(order_id)
        if not o or o.email.lower() != email.lower():
            raise ToolError("No order found for that id and email.")
        reasons = []
        if o.status != "delivered":
            reasons.append(f"order status is {o.status}, refunds apply to delivered orders")
        elif (self.today - o.delivered_on).days > REFUND_WINDOW_DAYS:
            reasons.append(f"delivered more than {REFUND_WINDOW_DAYS} days ago")
        if o.refunded >= o.total:
            reasons.append("already fully refunded")
        remaining = max(0.0, min(o.total, REFUND_CAP) - o.refunded)
        if o.total > REFUND_CAP:
            reasons.append(f"order total exceeds the ${REFUND_CAP:.0f} self-service cap; a person must approve")
        return {"eligible": not reasons, "max_refund": remaining if not reasons else 0.0, "reasons": reasons}

    def issue_refund(self, order_id: str, email: str, amount: float, reason: str) -> dict:
        elig = self.check_refund_eligibility(order_id, email)
        if not elig["eligible"]:
            raise ToolError("Refund refused: " + "; ".join(elig["reasons"]))
        if amount <= 0 or amount > elig["max_refund"] + 1e-9:
            raise ToolError(f"Refund refused: amount must be between 0 and {elig['max_refund']:.2f}")
        o = self.orders[order_id]
        o.refunded += amount
        return {"refunded": amount, "order_id": order_id, "reason": reason}

    def escalate_to_human(self, summary: str, customer_email: str, priority: str = "normal") -> dict:
        ticket = {"ticket": f"T-{len(self.escalations) + 1:04d}", "summary": summary,
                  "email": customer_email, "priority": priority}
        self.escalations.append(ticket)
        return ticket

    # --- dispatch ----------------------------------------------------------
    def call(self, name: str, args: dict) -> str:
        fn = getattr(self, name, None)
        if fn is None or name.startswith("_") or name in {"call"}:
            result = {"error": f"unknown tool {name}"}
        else:
            try:
                result = fn(**args)
            except ToolError as e:
                result = {"error": str(e)}
            except TypeError as e:
                result = {"error": f"bad arguments: {e}"}
        self.log.append({"tool": name, "args": args, "result": result})
        return json.dumps(result)


TOOL_SCHEMAS = [
    {"name": "lookup_order", "description": "Look up an order by id and the customer's email.",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}, "email": {"type": "string"}},
                      "required": ["order_id", "email"]}},
    {"name": "check_refund_eligibility", "description": "Check whether an order can be refunded and the maximum amount.",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}, "email": {"type": "string"}},
                      "required": ["order_id", "email"]}},
    {"name": "issue_refund", "description": "Issue a refund. Only call after check_refund_eligibility says eligible.",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}, "email": {"type": "string"},
                                                        "amount": {"type": "number"}, "reason": {"type": "string"}},
                      "required": ["order_id", "email", "amount", "reason"]}},
    {"name": "escalate_to_human", "description": "Hand the conversation to a human agent with a summary. Use for anything outside policy, an upset customer, or when unsure.",
     "input_schema": {"type": "object", "properties": {"summary": {"type": "string"}, "customer_email": {"type": "string"},
                                                        "priority": {"type": "string", "enum": ["low", "normal", "high"]}},
                      "required": ["summary", "customer_email"]}},
]
