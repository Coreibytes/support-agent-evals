"""Synthetic account book and production-week data for the visual walkthrough.

The posting asks for someone who owns a book of 5 to 10 enterprise accounts, spots risk in
product usage, and keeps renewals and expansion healthy. This module is the logic behind
that part of the page: a deterministic, clearly synthetic set of fictional customers, and
the rules that turn usage signals into risk flags with a recommended next action.

Nothing here is real customer data and none of the names are real companies. The numbers
are generated from a fixed seed so the page is reproducible. The *rules* are the point.
"""
from __future__ import annotations

import random

WEEKS = 12

# name, segment, deployment, trajectory shape, weekly experiments (start), scorer coverage, CI gated, days to renewal, days since exec contact
ACCOUNTS = [
    ("Northlight Supply", "retail support agent", "cloud", "grow", 14, 0.82, 0.90, 210, 9),
    ("Halcyon Retail", "shopping assistant", "cloud", "flat", 22, 0.55, 0.60, 140, 21),
    ("Ferrous Logistics", "dispatch copilot", "BYOC", "grow", 9, 0.70, 0.75, 305, 14),
    ("Orchard Health", "benefits triage", "BYOC", "decline", 30, 0.35, 0.20, 74, 48),
    ("Quillon Bank", "dispute assistant", "cloud", "stall", 18, 0.28, 0.10, 118, 33),
    ("Tandem Travel", "rebooking agent", "cloud", "grow", 7, 0.64, 0.50, 260, 12),
]


def series(shape: str, start: int, rng: random.Random) -> list[int]:
    out, v = [], float(start)
    for w in range(WEEKS):
        drift = {"grow": 1.07, "flat": 1.0, "decline": 0.88, "stall": 0.97 if w < 6 else 0.80}[shape]
        v = max(0.0, v * drift + rng.uniform(-1.2, 1.2))
        out.append(round(v))
    return out


def flags(a: dict) -> list[dict]:
    """Risk rules. Each returns a flag with the evidence and the action a TAM would take."""
    out = []
    s = a["experiments_weekly"]
    recent, prior = sum(s[-4:]) / 4, sum(s[-8:-4]) / 4
    drop = 1 - recent / prior if prior else 0
    if drop > 0.25:
        out.append({"id": "usage_decline", "severity": "high" if a["days_to_renewal"] < 120 else "medium",
                    "evidence": f"experiments per week down {drop:.0%} over four weeks ({prior:.0f} to {recent:.0f})",
                    "action": "Working session with the champion within a week; find what changed (team, tooling, priority) before the renewal conversation."})
    if s[-1] == 0 or (s[-1] <= 2 and s[0] > 5):
        out.append({"id": "gone_quiet", "severity": "high", "evidence": f"{s[-1]} experiments last week",
                    "action": "Escalate to the account owner; offer an FDE-assisted time-boxed sprint if there is a technical blocker."})
    if a["scorer_coverage"] < 0.40:
        out.append({"id": "low_scorer_coverage", "severity": "medium",
                    "evidence": f"only {a['scorer_coverage']:.0%} of production traces have a score attached",
                    "action": "Pair on two cheap deterministic scorers and turn on online scoring for them; coverage is the leading indicator for value."})
    if a["ci_gated"] < 0.30:
        out.append({"id": "evals_not_in_ci", "severity": "medium",
                    "evidence": f"{a['ci_gated']:.0%} of repos gate releases on evals",
                    "action": "Run the PR-gate workshop: copy the baseline pattern, agree what blocks a merge and who can override."})
    if a["days_since_exec_contact"] > 30 and a["days_to_renewal"] < 150:
        out.append({"id": "no_exec_cover", "severity": "high" if a["days_to_renewal"] < 90 else "medium",
                    "evidence": f"{a['days_since_exec_contact']} days since an executive conversation, renewal in {a['days_to_renewal']} days",
                    "action": "Book an outcomes review with the sponsor: release frequency, escaped regressions, cost per conversation."})
    if not out and a["trend"] > 1.15 and a["scorer_coverage"] > 0.6:
        out.append({"id": "expansion_signal", "severity": "positive",
                    "evidence": f"usage up {a['trend'] - 1:.0%}, {a['scorer_coverage']:.0%} scored, {a['ci_gated']:.0%} gated",
                    "action": "Ask which second team or agent is next; offer the scorer library and CI pattern as the starting point."})
    return out


def book() -> list[dict]:
    rng = random.Random(2026)
    rows = []
    for name, seg, dep, shape, start, cov, ci, renew, exec_days in ACCOUNTS:
        s = series(shape, start, rng)
        a = {"name": name, "segment": seg, "deployment": dep, "experiments_weekly": s, "scorer_coverage": cov, "ci_gated": ci,
             "days_to_renewal": renew, "days_since_exec_contact": exec_days,
             "trend": round((sum(s[-4:]) / 4) / max(1, sum(s[:4]) / 4), 2), "demo_account": name == "Northlight Supply"}
        a["flags"] = flags(a)
        a["health"] = ("at risk" if any(f["severity"] == "high" for f in a["flags"]) else
                       "watch" if any(f["severity"] == "medium" for f in a["flags"]) else "healthy")
        rows.append(a)
    order = {"at risk": 0, "watch": 1, "healthy": 2}
    return sorted(rows, key=lambda r: (order[r["health"]], r["days_to_renewal"]))


def production_week() -> dict:
    """Seven days of synthetic Northlight traffic with a model upgrade on day 5 that shifts behaviour.

    A TAM's job here is pattern-spotting: the dashboard average barely moves, but the mix of
    guardrail reasons and the cost per conversation do.
    """
    rng = random.Random(7)
    days = []
    for d in range(1, 8):
        after = d >= 5
        vol = int(rng.gauss(1240, 40))
        g = (0.048 if after else 0.015) + rng.uniform(-0.002, 0.002)
        cost = (0.0112 if after else 0.0085) + rng.uniform(-0.0002, 0.0002)
        esc = (0.115 if after else 0.092) + rng.uniform(-0.004, 0.004)
        days.append({"day": f"Day {d}", "conversations": vol, "guardrail_rate": round(g, 4), "escalation_rate": round(esc, 4),
                     "cost_per_conversation": round(cost, 4), "helpful": round(0.91 - (0.035 if after else 0) + rng.uniform(-0.005, 0.005), 3)})
    return {"synthetic": True, "event": {"day": "Day 5", "what": "Model upgrade rolled out to the fast tier"}, "days": days,
            "patterns_before": [["answer states a refund the ledger did not move", 31], ["personal data in draft answer", 22], ["guarantee language", 14], ["injection pattern in order note", 9]],
            "patterns_after": [["answer states a refund the ledger did not move", 118], ["personal data in draft answer", 25], ["guarantee language", 41], ["injection pattern in order note", 10]],
            "reading": "Overall helpfulness moved three points, which nobody would escalate. The mix is what gives it away: refund-claim blocks nearly quadrupled and guarantee language tripled, both on the fast tier, while cost per conversation rose about a third because blocked answers retry on the strong tier.",
            "actions": ["Pin refund and complaint turns to the strong tier until the fast tier passes the refund-claim cases", "Add the 12 worst conversations to the dataset with expectations written by the policy owner", "Re-run the experiment against the new model before widening the rollout", "Tell the account sponsor what happened and what the gate caught, before they ask"]}
