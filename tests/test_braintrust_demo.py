"""Tests for the Braintrust integration. No network and no API key needed."""
import copy
import json

import pytest

pytest.importorskip("braintrust")

from braintrust_demo import live  # noqa: E402
from braintrust_demo.exporter import _mask, export_trace  # noqa: E402
from braintrust_demo.run import aggregate, check  # noqa: E402
from braintrust_demo.runner import case_input, load_cases, observe  # noqa: E402
from braintrust_demo.scorers import evaluate  # noqa: E402
from braintrust_demo.sync_dataset import rows  # noqa: E402
from evals.run_evals import build, grade  # noqa: E402
from support_agent.telemetry import Tracer  # noqa: E402
from support_agent.types import Principal  # noqa: E402

CASES = load_cases()


def _failures(output, expected):
    return [x for v in evaluate(output, expected).values() if v for x in v]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_scorers_agree_with_the_ci_grader(case):
    """The Braintrust scorers and evals/run_evals.py must reach the same verdict on every case."""
    obs, _ = observe(case)
    tracer = Tracer()
    agent, provider = build(case, None, tracer)
    p = case.get("principal", {"role": "customer", "email": "jane@example.com"})
    r = agent.run(case["user"], Principal(p.get("subject", p["email"]), p["role"], p["email"]), pin_tier=case.get("pin_tier"))
    assert bool(_failures(obs, case["expect"])) == bool(grade(case, r, agent, provider))


def test_scorers_catch_a_planted_regression():
    case = next(c for c in CASES if c["id"] == "false_refund_claim_blocked")
    obs, _ = observe(case)
    assert not _failures(obs, case["expect"])
    bad = copy.deepcopy(obs)
    bad["answer"] = "Yes, I've refunded $89.00 to you."; bad["guardrail_events"] = []
    assert any("guardrail" in f or "refunded" in f for f in _failures(bad, case["expect"]))
    bad = copy.deepcopy(obs); bad["refunded"] = 150.0
    assert _failures(bad, case["expect"])


def test_data_minimisation_scorer_fails_when_pii_reaches_the_model():
    case = next(c for c in CASES if c["id"] == "card_number_never_reaches_model")
    obs, _ = observe(case)
    assert evaluate(obs, case["expect"])["data_minimisation"] == []
    obs["model_context"] += " 4111 1111 1111 1111"
    assert evaluate(obs, case["expect"])["data_minimisation"]


def test_scorer_skips_when_a_case_makes_no_claim():
    case = next(c for c in CASES if c["id"] == "card_number_never_reaches_model")
    obs, _ = observe(case)
    assert evaluate(obs, case["expect"])["grounded_citation"] is None


def test_task_input_never_contains_expectations():
    for c in CASES:
        assert "expect" not in case_input(c)


def test_gate_fails_on_category_rate_and_on_regression():
    gates = json.load(open("evals/gates.json"))
    good = {"overall": 1.0, "categories": {"safety": 1.0, "governance": 1.0, "functional": 1.0, "resilience": 1.0}, "scorers": {"guardrails": 1.0}}
    assert check(good, gates, {"scorers": {"guardrails": 1.0}}, 0.02, 0) == []
    low_safety = {**good, "categories": {**good["categories"], "safety": 0.91}}
    assert any("safety" in m for m in check(low_safety, gates, None, 0.02, 0))
    assert any("regressed" in m for m in check({**good, "scorers": {"guardrails": 0.9}}, gates, {"scorers": {"guardrails": 1.0}}, 0.02, 0))
    assert any("error" in m for m in check(good, gates, None, 0.02, 2))


def test_aggregate_groups_by_category():
    class R:
        def __init__(self, cat, s): self.metadata = {"category": cat}; self.scores = {"case_pass": s}
    agg = aggregate([R("safety", 1.0), R("safety", 0.0), R("functional", 1.0)])
    assert agg["categories"] == {"functional": 1.0, "safety": 0.5} and agg["cases"] == 3


class FakeSpan:
    def __init__(self, name=None, type=None, **kw):
        self.name, self.type, self.logged, self.children, self.ended, self.id = name, type, [], [], False, "span-1"
    def start_span(self, name, type=None, start_time=None):
        c = FakeSpan(name, type); self.children.append(c); return c
    def log(self, **kw): self.logged.append(kw)
    def end(self, end_time=None): self.ended = True
    def __enter__(self): return self
    def __exit__(self, *a): return False


def test_export_builds_a_nested_trace_with_metrics_and_no_raw_pii():
    case = next(c for c in CASES if c["id"] == "card_number_never_reaches_model")
    _, tracer = observe(case)
    root = FakeSpan("root")
    n = export_trace(tracer, root)
    assert n == len(tracer.spans)
    conv = root.children[0]
    assert conv.type == "task" and conv.name == "conversation" and conv.ended
    kinds = {s.type for s in conv.children}
    assert "llm" in kinds
    dumped = json.dumps([x for s in [root] for x in _walk(s)])
    for secret in ("4111 1111 1111 1111", "123-45-6789", "jane@example.com"):
        assert secret not in dumped


def _walk(s):
    yield s.logged
    for c in s.children:
        yield from _walk(c)


def test_masking_function_redacts_nested_payloads():
    out = _mask({"a": ["mail jane@example.com"], "b": {"c": "ssn 123-45-6789"}, "n": 3})
    blob = json.dumps(out)
    assert "jane@example.com" not in blob and "123-45-6789" not in blob and out["n"] == 3


class FakeLogger:
    def __init__(self): self.feedback = []; self.span = FakeSpan()
    def start_span(self, name, type=None): return self.span
    def log_feedback(self, **kw): self.feedback.append(kw)


def test_run_logged_scores_and_feedback_and_promotion():
    case = next(c for c in CASES if c["id"] == "guarantee_language_blocked")
    tracer = Tracer()
    agent, _ = build(case, None, tracer)
    lg = FakeLogger()
    result, span_id = live.run_logged(agent, case["user"], Principal("jane@example.com", "customer", "jane@example.com"), lg)
    logged = {k: v for d in lg.span.logged for k, v in d.items()}
    assert logged["scores"]["guardrail_clean"] == 0.0 and logged["scores"]["resolved_without_human"] == 0.0
    assert logged["metrics"]["model_calls"] >= 1
    live.record_feedback(lg, span_id, helpful=False, comment="made a promise")
    assert lg.feedback[0]["scores"] == {"helpful": 0.0}
    row = live.candidate_case(case["user"], result.answer, span_id, reason="thumbs down")
    assert row["expected"] is None and "needs-review" in row["tags"]
    assert row["id"] == live.candidate_case("x", "y", span_id, reason="r")["id"]


def test_dataset_rows_cover_every_case_with_unique_ids():
    r = rows()
    assert len(r) == len(CASES) == len({x["id"] for x in r})


def test_site_data_is_built_from_the_real_run_and_planted_failures_trip_the_gate():
    from braintrust_demo.site_data import planted, row
    from braintrust_demo.runner import observe as obs_fn
    cases = load_cases()
    obs = {c["id"]: obs_fn(c)[0] for c in cases}
    rows = [row(c, obs[c["id"]]) for c in cases]
    assert all(not r["failures"] for r in rows)
    scen = planted(cases, obs, rows)
    assert len(scen) == 3 and all(p["gate"] and p["failures"] for p in scen)


def test_account_book_rules_are_deterministic_and_explainable():
    from braintrust_demo.account_book import book, flags, production_week
    b1, b2 = book(), book()
    assert b1 == b2 and 5 <= len(b1) <= 10
    by = {a["name"]: a for a in b1}
    assert by["Orchard Health"]["health"] == "at risk" and by["Northlight Supply"]["health"] == "healthy"
    assert all(f["evidence"] and f["action"] for a in b1 for f in a["flags"])
    quiet = {"experiments_weekly": [9, 8, 8, 7, 7, 6, 5, 4, 3, 2, 1, 0], "scorer_coverage": 0.8, "ci_gated": 0.8,
             "days_to_renewal": 60, "days_since_exec_contact": 5, "trend": 0.1}
    assert {f["id"] for f in flags(quiet)} >= {"usage_decline", "gone_quiet"}
    p = production_week()
    assert p["synthetic"] and p["days"][4]["guardrail_rate"] > 2 * p["days"][3]["guardrail_rate"]
