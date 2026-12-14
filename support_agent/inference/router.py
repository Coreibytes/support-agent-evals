"""Model routing, budgets, retries, circuit breaker and fallback chain.

Routing is a cost decision made in code, not by the model: cheap reads go to the fast
tier, anything touching money or a complaint goes to the strong tier. Every call is
priced from config/models.json and charged to the conversation's budget. If a tier is
down (circuit open) or keeps failing, the next tier in the chain is tried; the last
link is `deterministic`, which returns a safe scripted reply instead of an outage.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from ..config import models
from ..types import RISK_ORDER, ModelReply, RiskTier
from .provider import Provider, ProviderError


@dataclass
class RouteDecision:
    tier: str
    reason: str


@dataclass
class CostLedger:
    """Per-conversation spend. Budgets are enforced by the agent loop."""
    calls: list[dict] = field(default_factory=list)

    @property
    def usd(self) -> float:
        return round(sum(c["usd"] for c in self.calls), 6)

    @property
    def tokens(self) -> int:
        return sum(c["input"] + c["output"] for c in self.calls)

    def charge(self, tier: str, model: str, reply: ModelReply, latency_ms: float) -> dict:
        t = models()["tiers"].get(tier, {"input_per_m": 0, "output_per_m": 0})
        usd = reply.input_tokens / 1e6 * t["input_per_m"] + reply.output_tokens / 1e6 * t["output_per_m"]
        rec = {"tier": tier, "model": model, "input": reply.input_tokens, "output": reply.output_tokens,
               "usd": round(usd, 6), "latency_ms": round(latency_ms, 1)}
        self.calls.append(rec)
        return rec


class CircuitBreaker:
    def __init__(self, failures_to_open: int, cooldown_s: float, clock=time.monotonic):
        self.failures_to_open, self.cooldown_s, self.clock = failures_to_open, cooldown_s, clock
        self.failures: dict[str, int] = {}
        self.opened_at: dict[str, float] = {}

    def is_open(self, key: str) -> bool:
        t = self.opened_at.get(key)
        if t is None:
            return False
        if self.clock() - t >= self.cooldown_s:
            del self.opened_at[key]; self.failures[key] = 0   # half-open: let one call through
            return False
        return True

    def record(self, key: str, ok: bool) -> None:
        if ok:
            self.failures[key] = 0
            return
        self.failures[key] = self.failures.get(key, 0) + 1
        if self.failures[key] >= self.failures_to_open:
            self.opened_at[key] = self.clock()


class Router:
    def __init__(self, providers: dict[str, Provider], sleep=time.sleep, clock=time.monotonic):
        self.cfg = models()
        self.providers = providers           # keyed by tier name
        self.breaker = CircuitBreaker(**self.cfg["routing"]["circuit_breaker"], clock=clock)
        self.sleep = sleep
        self.events: list[dict] = []

    def choose(self, user_text: str, highest_risk: RiskTier | None, pinned: str | None = None) -> RouteDecision:
        r = self.cfg["routing"]
        if pinned:
            return RouteDecision(pinned, "pinned by caller")
        low = user_text.lower()
        hit = next((k for k in r["strong_if_any"] if k in low), None)
        if hit:
            return RouteDecision("strong", f"keyword {hit!r}")
        if highest_risk and RISK_ORDER[highest_risk] >= RISK_ORDER[RiskTier(r["strong_if_risk_tier_at_least"])]:
            return RouteDecision("strong", f"tool risk {highest_risk.value}")
        return RouteDecision(r["default_tier"], "default")

    def complete(self, tier: str, *, system: str, messages: list[dict], tools: list[dict],
                 ledger: CostLedger, max_tokens: int | None = None) -> tuple[ModelReply, str]:
        """Try the tier, then its fallback chain. Returns (reply, tier_that_answered)."""
        chain = [tier] + self.cfg["routing"]["fallback_chain"].get(tier, [])
        last_err: Exception | None = None
        for t in chain:
            if t == "deterministic":
                self.events.append({"tier": t, "outcome": "fallback_reply"})
                return ModelReply(text="", tool_calls=[], model="deterministic", stop_reason="fallback"), t
            if self.breaker.is_open(t):
                self.events.append({"tier": t, "outcome": "circuit_open"})
                continue
            tc = self.cfg["tiers"][t]
            provider = self.providers.get(t)
            if provider is None:
                self.events.append({"tier": t, "outcome": "no_provider"})
                continue
            retries = self.cfg["routing"]["retries"]
            for attempt in range(1, retries["attempts"] + 1):
                t0 = time.perf_counter()
                try:
                    reply = provider.complete(model=tc["model"], system=system, messages=messages, tools=tools,
                                              max_tokens=max_tokens or tc["max_tokens"], timeout_s=tc["timeout_s"])
                    ledger.charge(t, tc["model"], reply, (time.perf_counter() - t0) * 1000)
                    self.breaker.record(t, True)
                    self.events.append({"tier": t, "outcome": "ok", "attempt": attempt})
                    return reply, t
                except ProviderError as e:
                    last_err = e
                    self.breaker.record(t, False)
                    self.events.append({"tier": t, "outcome": "error", "attempt": attempt, "error": str(e)})
                    if not e.retryable or attempt == retries["attempts"]:
                        break
                    self.sleep(retries["backoff_s"] * attempt)
        raise ProviderError(f"all tiers failed: {last_err}", retryable=False)
