"""Live Messages API adapter. Offline runs do not need an SDK or credentials."""
from __future__ import annotations

from ..types import ModelReply, ToolCall
from .provider import ProviderError


class AnthropicProvider:
    def __init__(self, *, client=None):
        import anthropic
        self._sdk = anthropic
        # Retry and fallback budgets belong to the router.
        self.client = client if client is not None else anthropic.Anthropic(max_retries=0)

    def complete(self, *, model, system, messages, tools, max_tokens, timeout_s) -> ModelReply:
        a = self._sdk
        # The strict API accepts only a subset of JSON Schema. Leave the registry
        # untouched so the dispatcher still enforces all local business constraints.
        wire_tools = [
            {**tool, "input_schema": a.transform_schema(tool["input_schema"])}
            if tool.get("strict") else tool for tool in tools
        ]
        try:
            resp = self.client.with_options(timeout=timeout_s, max_retries=0).messages.create(
                model=model, max_tokens=max_tokens, system=system,
                messages=messages, **({"tools": wire_tools} if wire_tools else {}))
        except a.RateLimitError as e:
            raise ProviderError("provider rate limited the request", retryable=True) from e
        except a.APITimeoutError as e:
            raise ProviderError("provider timeout", retryable=True) from e
        except a.APIStatusError as e:
            raise ProviderError(f"provider status {e.status_code}", retryable=e.status_code >= 500) from e
        except a.APIConnectionError as e:
            raise ProviderError("provider connection failed", retryable=True) from e
        except a.APIResponseValidationError as e:
            raise ProviderError("invalid provider response", retryable=False) from e

        out = ModelReply(model=resp.model, stop_reason=resp.stop_reason or "fallback",
                         input_tokens=resp.usage.input_tokens, output_tokens=resp.usage.output_tokens)
        # Account for incomplete responses, but never execute a partial tool call.
        if out.stop_reason == "refusal":
            return out
        if out.stop_reason not in ("tool_use", "end_turn", "stop_sequence"):
            out.stop_reason = "fallback"
            return out
        for block in resp.content:
            if block.type == "text":
                out.text += block.text
            elif block.type == "tool_use":
                if out.stop_reason != "tool_use" or not isinstance(block.input, dict):
                    out.tool_calls.clear()
                    out.stop_reason = "fallback"
                    return out
                out.tool_calls.append(ToolCall(block.id, block.name, dict(block.input)))
        if not out.tool_calls and (out.stop_reason == "tool_use" or not out.text.strip()):
            out.stop_reason = "fallback"
        return out
