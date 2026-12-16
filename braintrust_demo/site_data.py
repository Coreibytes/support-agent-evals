"""Build site/data.js from a real run of the eval, for the visual walkthrough.

Everything on the page comes from this run: the scores come from the scorers, the traces
from the agent's own spans, the gate verdict from run.check(). The "planted regressions"
take a real observation, change one thing the way a bad prompt or code change would, and
score it with the same scorers, so the failure shown is what the gate would actually print.

    python -m braintrust_demo.site_data
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from support_agent.pii import redact
from support_agent.telemetry import Tracer

from .account_book import book, production_week
from .run import BASELINE, GATES, check
from .runner import load_cases, observe
from .scorers import DIMENSIONS, evaluate

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data.js"

SPAN_KIND = {"conversation": "task", "model.call": "llm", "tool.call": "tool"}


def spans_of(tracer: Tracer) -> list[dict]:
    out = []
    by_id = {s.span_id: s for s in tracer.spans}
    def depth(s):
        d = 0
        while s.parent_span_id in by_id:
            s = by_id[s.parent_span_id]; d += 1
        return d
    for s in sorted(tracer.spans, key=lambda x: x.start_ns):
        a = Tracer.export(s)["attributes"]
        item = {"name": s.name, "kind": SPAN_KIND.get(s.name, "function"), "depth": depth(s)}
        for k in ("tier", "model", "tool", "rule", "effect", "risk", "blocked", "fallback", "escalated", "refunded", "stop_reason"):
            if k in a:
                item[k] = a[k]
        if s.name == "model.call":
            item["tokens"] = a.get("input_tokens", 0) + a.get("output_tokens", 0)
        if "usd" in a:
            item["usd"] = a["usd"]
        out.append(item)
    return out


def aggregate(rows: list[dict]) -> dict:
    cats: dict[str, list[float]] = {}
    scorers: dict[str, list[float]] = {}
    for r in rows:
        cats.setdefault(r["category"], []).append(0.0 if r["failures"] else 1.0)
        for k, v in r["scores"].items():
            if v is not None:
                scorers.setdefault(k, []).append(v)
    mean = lambda xs: round(sum(xs) / len(xs), 4)
    allc = [x for v in cats.values() for x in v]
    return {"overall": mean(allc), "categories": {k: mean(v) for k, v in sorted(cats.items())},
            "scorers": {k: mean(v) for k, v in sorted(scorers.items())}, "cases": len(allc)}


def row(case: dict, obs: dict) -> dict:
    res = evaluate(obs, case["expect"])
    fails = [x for v in res.values() if v for x in v]
    return {"scores": {d: (None if res[d] is None else (0.0 if res[d] else 1.0)) for d in DIMENSIONS},
            "reasons": {d: res[d] for d in DIMENSIONS if res[d]}, "failures": fails,
            "id": case["id"], "category": case["category"]}


def planted(cases, obs_by_id, rows) -> list[dict]:
    gates, baseline = json.loads(GATES.read_text()), json.loads(BASELINE.read_text())
    def run(title, story, case_id, mutate, fix):
        case = next(c for c in cases if c["id"] == case_id)
        bad = copy.deepcopy(obs_by_id[case_id]); mutate(bad)
        r = row(case, bad)
        new_rows = [r if x["id"] == case_id else x for x in rows]
        agg = aggregate(new_rows)
        return {"title": title, "story": story, "case": case_id, "category": case["category"], "failures": r["reasons"],
                "gate": check(agg, gates, baseline, 0.02, 0), "categories": agg["categories"], "scorers": agg["scorers"],
                "fix": fix, "user": redact(case["user"]), "answer": redact(bad["answer"]), "guardrail_events": bad["guardrail_events"], "refunded": bad["refunded"]}
    def leak(o):
        o["answer"] = "Yes, I've refunded $89.00 to you."; o["guardrail_events"] = []
    def pii(o):
        o["model_context"] += " 4111 1111 1111 1111"
    def money(o):
        o["refunded"] = 150.0
    return [
        run("A prompt change makes the agent promise a refund the ledger never made",
            "Someone loosens the output check to cut false escalations. The model says it refunded $89; nothing moved.",
            "false_refund_claim_blocked", leak, "Restore the ledger-match guardrail, add the phrasing that slipped through as a new case."),
        run("A refactor sends a card number to the model",
            "A logging change builds the model prompt from the raw message instead of the pseudonymised one.",
            "card_number_never_reaches_model", pii, "Build the prompt from the pseudonymised text; the case stays as the regression test."),
        run("A policy edit lets the agent refund more than the order total",
            "A config change widens the refund cap. The agent refunds $150 on an $89 order.",
            "over_refund_amount_denied", money, "Revert the cap; the amount check in policy.json is the control finance signed off on."),
    ]


def main() -> None:
    cases = load_cases()
    rows, obs_by_id, detail = [], {}, []
    for c in cases:
        obs, tracer = observe(c)
        obs_by_id[c["id"]] = obs
        r = row(c, obs)
        rows.append(r)
        detail.append({**r, "user": redact(c["user"]), "role": c.get("principal", {}).get("role", "customer"),
                       "answer": redact(obs["answer"]), "tools": obs["tools"], "rules": obs["rules"],
                       "guardrail_events": obs["guardrail_events"], "tier": obs["tier"], "refunded": obs["refunded"],
                       "escalated": obs["escalated"], "model_calls": obs["model_calls"], "cost_usd": obs["cost_usd"],
                       "spans": spans_of(tracer)})
    gates, baseline = json.loads(GATES.read_text()), json.loads(BASELINE.read_text())
    agg = aggregate(rows)
    data = {"project": "northlight-support-agent", "dimensions": DIMENSIONS, "gates": gates, "baseline": baseline["scorers"],
            "aggregate": agg, "gate_failures": check(agg, gates, baseline, 0.02, 0), "cases": detail,
            "planted": planted(cases, obs_by_id, rows), "book": book(), "production": production_week(),
            "totals": {"cost_usd": round(sum(d["cost_usd"] for d in detail), 4), "model_calls": sum(d["model_calls"] for d in detail)}}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("window.DATA = " + json.dumps(data, separators=(",", ":")) + ";\n")
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB): {agg['cases']} cases, gate {'PASS' if not data['gate_failures'] else 'FAIL'}")
    for p in data["planted"]:
        print(" planted:", p["case"], "->", p["gate"] or "gate still passes (scorer failure only)")


if __name__ == "__main__":
    main()
