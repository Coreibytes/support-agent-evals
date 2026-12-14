"""Shared dataclasses. Kept dependency-free so every module can import them."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class RiskTier(str, Enum):
    """How much damage a tool can do. Drives routing, approval and audit detail."""
    read = "read"          # no side effects
    write = "write"        # mutates state, reversible
    money = "money"        # moves money or legal commitments, irreversible


RISK_ORDER = {RiskTier.read: 0, RiskTier.write: 1, RiskTier.money: 2}


@dataclass(frozen=True)
class Principal:
    """Who is acting. Set by the channel that authenticated them, never by the model."""
    subject: str                     # stable id, e.g. customer id or employee id
    role: str                        # key in config/roles.json
    email: str | None = None         # verified email for scope checks
    tenant: str = "northlight"


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict[str, Any]


@dataclass
class ModelReply:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    stop_reason: str = "end_turn"
    model: str = "scripted"


class Effect(str, Enum):
    allow = "allow"
    deny = "deny"
    require_approval = "require_approval"


@dataclass
class Decision:
    effect: Effect
    rule: str                  # id of the rule that decided, for the audit trail
    reason: str = ""
    approval_id: str | None = None

    @property
    def allowed(self) -> bool:
        return self.effect is Effect.allow
