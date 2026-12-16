"""Map the runtime's own trace onto Braintrust spans, with PII masked on the way out.

The agent emits vendor-neutral spans (telemetry.py). This adapter turns each conversation
into a Braintrust trace: the conversation is the task span, model calls are `llm` spans
with token and cost metrics, tool calls are `tool` spans, and policy and guardrail checks
are `function` spans carrying the rule id that decided. Attribute values were already
redacted by Tracer.export; the masking function below is a second, independent barrier
for anything logged through the SDK directly.
"""
from __future__ import annotations

from support_agent.pii import redact
from support_agent.telemetry import Span, Tracer

_TYPES = {"conversation": "task", "model.call": "llm", "tool.call": "tool"}


def _mask(value):
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {k: _mask(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_mask(v) for v in value]
    return value


def install_masking() -> None:
    """Redact personal data from every payload before the SDK sends it. Safe to call twice."""
    import braintrust
    braintrust.set_masking_function(_mask)


def _span_type(name: str) -> str:
    return _TYPES.get(name, "function")


def _metrics(s: Span) -> dict:
    a = s.attributes
    if s.name == "model.call":
        i, o = a.get("input_tokens", 0), a.get("output_tokens", 0)
        return {"prompt_tokens": i, "completion_tokens": o, "tokens": i + o, "estimated_cost": a.get("usd", 0.0)}
    if s.name == "conversation":
        return {"estimated_cost": a.get("usd", 0.0)}
    return {}


def export_trace(tracer: Tracer | list[Span], parent) -> int:
    """Create Braintrust spans under `parent` (any object with start_span/log/end). Returns the span count.

    Accepts a Tracer or a plain list of spans, so a long-lived production tracer can export one conversation at a time.
    """
    spans = list(getattr(tracer, "spans", tracer))
    children: dict[str | None, list[Span]] = {}
    for s in spans:
        children.setdefault(s.parent_span_id, []).append(s)
    ids = {s.span_id for s in spans}
    roots = [s for s in spans if s.parent_span_id not in ids]
    count = 0

    def emit(s: Span, under) -> None:
        nonlocal count
        attrs = Tracer.export(s)["attributes"]          # redacted
        bt = under.start_span(name=s.name, type=_span_type(s.name), start_time=s.start_ns / 1e9)
        meta = {k: v for k, v in attrs.items() if k not in ("input_tokens", "output_tokens", "usd")}
        meta["status"] = s.status
        bt.log(metadata=meta, metrics=_metrics(s) or None, error=attrs.get("error") if s.status == "error" else None)
        count += 1
        for c in sorted(children.get(s.span_id, []), key=lambda x: x.start_ns):
            emit(c, bt)
        bt.end(end_time=s.end_ns / 1e9)

    for r in sorted(roots, key=lambda x: x.start_ns):
        emit(r, parent)
    return count
