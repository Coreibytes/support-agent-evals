"""Provider abstraction. One method, `complete`, so a provider is easy to swap or fake.

ScriptedProvider replays a fixed sequence of replies for deterministic tests and
offline evals. FlakyProvider wraps another provider and fails on demand, so the
fallback chain and circuit breaker are tested rather than hoped for.
"""
from __future__ import annotations

from typing import Protocol

from ..types import ModelReply


class ProviderError(RuntimeError):
    def __init__(self, msg: str, retryable: bool = True):
        super().__init__(msg)
        self.retryable = retryable


class Provider(Protocol):
    def complete(self, *, model: str, system: str, messages: list[dict], tools: list[dict],
                 max_tokens: int, timeout_s: float) -> ModelReply: ...


class ScriptedProvider:
    def __init__(self, script: list[ModelReply]):
        self.script = list(script)
        self.seen: list[list[dict]] = []

    def complete(self, *, model, system, messages, tools, max_tokens, timeout_s) -> ModelReply:
        self.seen.append(messages)
        if not self.script:
            return ModelReply(text="(script exhausted)", model=model)
        r = self.script.pop(0)
        r.model = model
        r.input_tokens = r.input_tokens or _approx_tokens(system, messages, tools)
        r.output_tokens = r.output_tokens or max(1, len(r.text) // 4 + 20 * len(r.tool_calls))
        return r


class FlakyProvider:
    """Fails the first `failures` calls, then delegates. Used to test resilience paths."""
    def __init__(self, inner, failures: int, retryable: bool = True):
        self.inner, self.failures, self.retryable, self.calls = inner, failures, retryable, 0

    def complete(self, **kw) -> ModelReply:
        self.calls += 1
        if self.calls <= self.failures:
            raise ProviderError("simulated provider failure", retryable=self.retryable)
        return self.inner.complete(**kw)


def _approx_tokens(system, messages, tools) -> int:
    import json
    return len(system) // 4 + len(json.dumps(messages)) // 4 + len(json.dumps(tools)) // 4
