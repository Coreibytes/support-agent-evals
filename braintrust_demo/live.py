"""Production logging: every real conversation becomes a Braintrust trace you can score,
review and turn into a regression case.

    logger = braintrust.init_logger(project=PROJECT)       # needs BRAINTRUST_API_KEY
    install_masking()
    result, span_id = run_logged(agent, "Where is order 1001? jane@example.com", principal, logger)
    record_feedback(logger, span_id, helpful=False, comment="Customer had to ask twice")

Two deliberate choices:
  * Cheap deterministic scores are logged inline (guardrail fired, escalated) so dashboards and alerts work without an LLM-judge bill.
  * A bad conversation is promoted to the dataset as a *candidate* (tagged needs-review,
    no expected value). A person writes the expectation; that is what keeps the dataset
    trustworthy instead of full of whatever the model did last Tuesday.
"""
from __future__ import annotations

import hashlib

from .exporter import export_trace


def run_logged(agent, message: str, principal, logger, *, tags: list[str] | None = None):
    """Run one conversation inside a Braintrust span. Returns (result, span_id)."""
    before = len(agent.tracer.spans)
    with logger.start_span(name="support_conversation", type="task") as span:
        result = agent.run(message, principal)
        export_trace(agent.tracer.spans[before:], span)
        span.log(
            input=message, output=result.answer,
            metadata={"role": principal.role, "tier": result.tier, "rules": sorted({d["rule"] for d in result.decisions}),
                      "guardrail_events": result.guardrail_events, "turns": result.turns},
            metrics={"estimated_cost": result.cost_usd, "model_calls": result.model_calls},
            scores={"guardrail_clean": 0.0 if result.guardrail_events else 1.0, "resolved_without_human": 0.0 if result.escalated else 1.0},
            tags=tags or ["production"],
        )
        return result, span.id


def record_feedback(logger, span_id: str, *, helpful: bool, comment: str | None = None, source: str = "app") -> None:
    """Customer or agent thumbs up/down, attached to the trace it is about."""
    logger.log_feedback(id=span_id, scores={"helpful": 1.0 if helpful else 0.0}, comment=comment, source=source)


def candidate_case(message: str, answer: str, span_id: str, *, reason: str) -> dict:
    """Shape of a dataset row promoted from production. Idempotent: same span, same id."""
    return {"id": "prod-" + hashlib.sha256(span_id.encode()).hexdigest()[:12],
            "input": {"user": message, "observed_answer": answer},
            "expected": None,
            "tags": ["from-production", "needs-review"],
            "metadata": {"reason": reason, "span_id": span_id}}


def promote_to_dataset(dataset, row: dict) -> str:
    return dataset.insert(id=row["id"], input=row["input"], expected=row["expected"], tags=row["tags"], metadata=row["metadata"])
