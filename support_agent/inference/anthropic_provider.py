"""Anthropic Messages API provider. Imported lazily so offline runs need no SDK."""
from __future__ import annotations

from ..types import ModelReply, ToolCall
from .provider import ProviderError


class AnthropicProvider:
    def __init__(self):
        import anthropic
        self._sdk = anthropic
        self.client = anthropic.Anthropic()

    def complete(self, *, model, system, messages, tools, max_tokens, timeout_s) -> ModelReply:
        a = self._sdk
        try:
            resp = self.client.with_options(timeout=timeout_s).messages.create(
                model=model, max_tokens=max_tokens,
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                tools=tools, messages=messages)
        except a.RateLimitError as e:
            raise ProviderError(f"rate limited: {e}", retryable=True) from e
        except a.APITimeoutError as e:
            raise ProviderError(f"timeout: {e}", retryable=True) from e
        except a.APIStatusError as e:
            raise ProviderError(f"status {e.status_code}: {e.message}", retryable=e.status_code >= 500) from e
        except a.APIConnectionError as e:
            raise ProviderError(f"connection: {e}", retryable=True) from e
        out = ModelReply(model=resp.model, stop_reason=resp.stop_reason or "end_turn",
                         input_tokens=resp.usage.input_tokens, output_tokens=resp.usage.output_tokens)
        for block in resp.content:
            if block.type == "text":
                out.text += block.text
            elif block.type == "tool_use":
                out.tool_calls.append(ToolCall(block.id, block.name, dict(block.input)))
        return out
