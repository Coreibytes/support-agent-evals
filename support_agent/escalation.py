"""Human review queue: structured handoff packets with SLA priority."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from .config import policy


@dataclass
class Handoff:
    ticket: str
    conversation_id: str
    summary: str
    priority: str
    customer_subject: str
    tools_called: list[str]
    policy_decisions: list[dict]
    answer_given: str
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    @property
    def sla_minutes(self) -> int:
        return policy()["escalation"]["sla_minutes"][self.priority]


class ReviewQueue:
    def __init__(self):
        self.items: list[Handoff] = []

    def push(self, h: Handoff) -> Handoff:
        self.items.append(h)
        return h

    def by_priority(self) -> list[Handoff]:
        order = {"high": 0, "normal": 1, "low": 2}
        return sorted(self.items, key=lambda h: (order[h.priority], h.created_at))
