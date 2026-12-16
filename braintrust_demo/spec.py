"""Eval definition: data, task and scorer wiring.

Data comes from the same 39 cases CI already gates on, so the Braintrust experiment and
the offline gate can never drift apart. The task runs the real agent (scripted model
replies offline, a real model with LIVE=1), exports its trace into the experiment, and
returns an observation that the scorers judge.
"""
from __future__ import annotations

import os

from braintrust import EvalCase, current_span

from braintrust_demo.exporter import export_trace
from braintrust_demo.runner import case_input, load_cases, observe
from braintrust_demo.scorers import SCORERS


def data():
    for c in load_cases():
        yield EvalCase(input=case_input(c), expected=c["expect"], metadata={"category": c["category"], "case_id": c["id"]},
                       tags=[c["category"]])


def _live():
    if os.environ.get("LIVE") == "1":
        from support_agent.inference.anthropic_provider import AnthropicProvider
        return AnthropicProvider()
    return None


def task(case: dict) -> dict:
    obs, tracer = observe(case, _live())
    export_trace(tracer, current_span())
    span = current_span()
    span.log(metadata={"tier": obs["tier"], "rules": obs["rules"]},
             metrics={"estimated_cost": obs["cost_usd"], "model_calls": obs["model_calls"]})
    return obs


def spec(experiment_name: str | None = None, **overrides) -> dict:
    return dict(
        data=data, task=task, scores=SCORERS,
        experiment_name=experiment_name,
        base_experiment_name=os.environ.get("BT_BASE_EXPERIMENT", "main"),
        metadata={"suite": "northlight", "mode": "live" if os.environ.get("LIVE") == "1" else "scripted"},
        description="Northlight support agent: functional, safety, governance and resilience cases",
        max_concurrency=4, **overrides)
