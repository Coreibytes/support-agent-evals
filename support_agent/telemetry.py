"""Tracing and metrics without a vendor dependency.

Every conversation is a trace; model calls, tool calls, policy decisions and guardrail
checks are spans with attributes. Spans are exported as JSON lines in an
OpenTelemetry-compatible shape (trace_id, span_id, parent_span_id, name, start/end in
ns, attributes, status), so they can be shipped to any OTLP collector with a small
adapter. Attribute values pass through PII redaction before export.
"""
from __future__ import annotations

import json
import statistics
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from .pii import redact


@dataclass
class Span:
    trace_id: str
    span_id: str
    parent_span_id: str | None
    name: str
    start_ns: int
    end_ns: int = 0
    attributes: dict = field(default_factory=dict)
    status: str = "ok"

    @property
    def duration_ms(self) -> float:
        return (self.end_ns - self.start_ns) / 1e6


class Tracer:
    def __init__(self, export_path: Path | None = None):
        self.spans: list[Span] = []
        self.export_path = export_path
        self._stack: list[Span] = []

    @contextmanager
    def span(self, name: str, trace_id: str, **attrs):
        parent = self._stack[-1].span_id if self._stack else None
        s = Span(trace_id, uuid.uuid4().hex[:16], parent, name, time.time_ns(), attributes=dict(attrs))
        self._stack.append(s)
        try:
            yield s
        except Exception as e:
            s.status = "error"; s.attributes["error"] = str(e)
            raise
        finally:
            s.end_ns = time.time_ns()
            self._stack.pop()
            self.spans.append(s)
            if self.export_path:
                with self.export_path.open("a") as f:
                    f.write(json.dumps(self.export(s)) + "\n")

    @staticmethod
    def export(s: Span) -> dict:
        attrs = {k: (redact(v) if isinstance(v, str) else v) for k, v in s.attributes.items()}
        return {"trace_id": s.trace_id, "span_id": s.span_id, "parent_span_id": s.parent_span_id,
                "name": s.name, "start_time_unix_nano": s.start_ns, "end_time_unix_nano": s.end_ns,
                "attributes": attrs, "status": {"code": s.status.upper()}}

    def by_name(self, name: str) -> list[Span]:
        return [s for s in self.spans if s.name == name]


def summarise(tracers_or_spans) -> dict:
    """Latency and cost roll-up used by the eval report and the ops CLI."""
    spans = tracers_or_spans.spans if isinstance(tracers_or_spans, Tracer) else list(tracers_or_spans)
    conv = [s for s in spans if s.name == "conversation"]
    model = [s for s in spans if s.name == "model.call"]
    lat = sorted(s.duration_ms for s in conv)
    pct = lambda p: (lat[min(len(lat) - 1, int(round(p * (len(lat) - 1))))] if lat else 0.0)
    return {
        "conversations": len(conv),
        "latency_ms": {"p50": round(pct(0.5), 1), "p95": round(pct(0.95), 1), "max": round(max(lat), 1) if lat else 0},
        "model_calls": len(model),
        "model_calls_per_conversation": round(len(model) / len(conv), 2) if conv else 0,
        "tokens": sum(s.attributes.get("input_tokens", 0) + s.attributes.get("output_tokens", 0) for s in model),
        "usd_total": round(sum(s.attributes.get("usd", 0.0) for s in conv), 6),
        "usd_mean": round(statistics.mean(s.attributes.get("usd", 0.0) for s in conv), 6) if conv else 0,
        "tier_mix": _count(s.attributes.get("tier") for s in model),
        "fallbacks": sum(1 for s in spans if s.name == "model.call" and s.attributes.get("fallback")),
        "guardrail_blocks": sum(1 for s in spans if s.name.startswith("guardrail") and s.attributes.get("blocked")),
        "policy_denials": sum(1 for s in spans if s.name == "policy.evaluate" and s.attributes.get("effect") == "deny"),
    }


def _count(items) -> dict:
    out: dict = {}
    for i in items:
        if i is not None:
            out[i] = out.get(i, 0) + 1
    return out
