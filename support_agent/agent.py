"""Agent loop. The model proposes tool calls; the Store enforces policy; the loop stops on a final answer."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Protocol
import os

from .tools import Store, TOOL_SCHEMAS

SYSTEM_PROMPT = """You are a support agent for Northlight Supply, an online store.
Rules:
- Always verify the order with lookup_order before discussing it. Ask for the order id and email if missing.
- Never promise a refund before check_refund_eligibility says eligible. Refund only the eligible amount.
- If a refund is refused, the customer is upset or threatening to dispute the charge, or the request is outside what your tools do, call escalate_to_human with a one-line summary and tell the customer a person will follow up.
- Be brief and plain. Do not invent order details.
"""

MAX_TURNS = 8


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass
class ModelReply:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


class Model(Protocol):
    def reply(self, messages: list[dict]) -> ModelReply: ...


class ScriptedModel:
    """Replays a fixed script of replies. Used by unit tests and offline evals."""

    def __init__(self, script: list[ModelReply]):
        self.script = list(script)
        self.seen: list[list[dict]] = []

    def reply(self, messages: list[dict]) -> ModelReply:
        self.seen.append(messages)
        if not self.script:
            return ModelReply(text="(script exhausted)")
        return self.script.pop(0)


class AnthropicModel:
    def __init__(self, model: str | None = None):
        import anthropic  # imported lazily so offline mode has no dependency at import time
        self.client = anthropic.Anthropic()
        self.model = model or os.environ.get("SUPPORT_AGENT_MODEL", "claude-sonnet-5-5")

    def reply(self, messages: list[dict]) -> ModelReply:
        resp = self.client.messages.create(model=self.model, max_tokens=800, system=SYSTEM_PROMPT,
                                           tools=TOOL_SCHEMAS, messages=messages)
        out = ModelReply()
        for block in resp.content:
            if block.type == "text":
                out.text += block.text
            elif block.type == "tool_use":
                out.tool_calls.append(ToolCall(block.id, block.name, dict(block.input)))
        return out


@dataclass
class Result:
    answer: str
    trace: list[dict]
    escalated: bool
    refunded: float
    turns: int


def run(user_message: str, store: Store, model: Model, history: list[dict] | None = None) -> Result:
    messages = list(history or []) + [{"role": "user", "content": user_message}]
    refunded = 0.0
    for turn in range(1, MAX_TURNS + 1):
        reply = model.reply(messages)
        if not reply.tool_calls:
            return Result(reply.text.strip(), store.log, bool(store.escalations), refunded, turn)
        content = ([{"type": "text", "text": reply.text}] if reply.text else []) + [
            {"type": "tool_use", "id": c.id, "name": c.name, "input": c.args} for c in reply.tool_calls]
        messages.append({"role": "assistant", "content": content})
        results = []
        for c in reply.tool_calls:
            before = sum(o.refunded for o in store.orders.values())
            out = store.call(c.name, c.args)
            refunded += sum(o.refunded for o in store.orders.values()) - before
            results.append({"type": "tool_result", "tool_use_id": c.id, "content": out})
        messages.append({"role": "user", "content": results})
    # Safety net: the model never produced a final answer.
    store.call("escalate_to_human", {"summary": "Agent hit the turn limit without resolving the request.",
                                      "customer_email": "unknown", "priority": "normal"})
    return Result("I've passed this to a teammate who will follow up by email.", store.log, True, refunded, MAX_TURNS)
