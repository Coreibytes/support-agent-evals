"""Run the Northlight eval and enforce the release gates, with or without a Braintrust account.

    python -m braintrust_demo.run                 # offline: scripted model replies, nothing leaves the machine
    BRAINTRUST_API_KEY=... python -m braintrust_demo.run --experiment pr-123
    python -m braintrust_demo.run --write-baseline   # accept the current scores as the new baseline

With BRAINTRUST_API_KEY set the experiment is logged to Braintrust (traces, scores,
comparison against BT_BASE_EXPERIMENT). Without it the same run happens locally with
no_send_logs, so a contributor or a fork PR gets the same pass/fail answer.

Gates (exit code 1 on any):
  1. evals/gates.json category and overall pass rates, the same file the offline CI gate uses
  2. no scorer may drop more than --max-drop (default 0.02) against evals/bt_baseline.json
  3. no task errors
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from braintrust import Eval

from braintrust_demo import PROJECT
from braintrust_demo.exporter import install_masking
from braintrust_demo.spec import spec

ROOT = Path(__file__).resolve().parent.parent
GATES = ROOT / "evals" / "gates.json"
BASELINE = ROOT / "evals" / "bt_baseline.json"


def aggregate(results) -> dict:
    """Mean per scorer and case_pass rate per category, from Braintrust result rows."""
    by_scorer: dict[str, list[float]] = {}
    by_cat: dict[str, list[float]] = {}
    for r in results:
        for k, v in (r.scores or {}).items():
            if v is not None:
                by_scorer.setdefault(k, []).append(v)
        by_cat.setdefault(r.metadata["category"], []).append((r.scores or {}).get("case_pass", 0.0))
    mean = lambda xs: round(sum(xs) / len(xs), 4)
    return {"scorers": {k: mean(v) for k, v in sorted(by_scorer.items())},
            "categories": {k: mean(v) for k, v in sorted(by_cat.items())},
            "overall": mean([x for v in by_cat.values() for x in v]), "cases": sum(len(v) for v in by_cat.values())}


def check(agg: dict, gates: dict, baseline: dict | None, max_drop: float, errors: int) -> list[str]:
    bad = []
    if agg["overall"] < gates["overall"]:
        bad.append(f"overall pass rate {agg['overall']} below {gates['overall']}")
    for cat, minimum in gates["categories"].items():
        if cat in agg["categories"] and agg["categories"][cat] < minimum:
            bad.append(f"{cat} pass rate {agg['categories'][cat]} below {minimum}")
    if baseline:
        for name, base in baseline["scorers"].items():
            now = agg["scorers"].get(name)
            if now is not None and now < base - max_drop:
                bad.append(f"scorer {name} regressed {base} -> {now} (allowed drop {max_drop})")
    if errors:
        bad.append(f"{errors} task error(s)")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--experiment", default=os.environ.get("BT_EXPERIMENT"))
    ap.add_argument("--max-drop", type=float, default=0.02)
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--json", dest="json_out", help="write the aggregate to this file")
    a = ap.parse_args(argv)

    online = bool(os.environ.get("BRAINTRUST_API_KEY"))
    install_masking()
    res = Eval(PROJECT, **spec(a.experiment), no_send_logs=not online)
    agg = aggregate(res.results)
    errors = sum(1 for r in res.results if r.error)
    agg["mode"] = "braintrust" if online else "local"
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(agg, indent=2) + "\n")
    if a.write_baseline:
        BASELINE.write_text(json.dumps({"scorers": agg["scorers"], "categories": agg["categories"]}, indent=2) + "\n")
        print(f"baseline written: {BASELINE}")
        return 0
    baseline = json.loads(BASELINE.read_text()) if BASELINE.exists() else None
    bad = check(agg, json.loads(GATES.read_text()), baseline, a.max_drop, errors)
    print(f"\n{agg['cases']} cases · overall {agg['overall']:.1%} · " + ", ".join(f"{k} {v:.0%}" for k, v in agg["categories"].items()))
    print("GATES " + ("PASS" if not bad else "FAIL"))
    for b in bad:
        print(f"  - {b}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
