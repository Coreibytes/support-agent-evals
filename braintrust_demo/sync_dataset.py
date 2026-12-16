"""Publish the 39 regression cases as a Braintrust dataset so non-engineers can browse,
filter and extend them in the UI, and so an experiment can be run against a pinned
dataset version.

    python -m braintrust_demo.sync_dataset --dry-run
    BRAINTRUST_API_KEY=... python -m braintrust_demo.sync_dataset

Rows are keyed by case id, so re-running updates rather than duplicates. Cases a person
adds in the UI (or promotes from production) are left alone.
"""
from __future__ import annotations

import argparse
import os
import sys

from . import PROJECT
from .runner import case_input, load_cases

DATASET = "northlight-regression"


def rows() -> list[dict]:
    return [{"id": c["id"], "input": case_input(c), "expected": c["expect"], "tags": [c["category"]],
             "metadata": {"category": c["category"], "source": "repo"}} for c in load_cases()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    data = rows()
    if a.dry_run:
        cats: dict[str, int] = {}
        for r in data:
            cats[r["metadata"]["category"]] = cats.get(r["metadata"]["category"], 0) + 1
        print(f"would upsert {len(data)} rows into {PROJECT}/{DATASET}: {cats}")
        return 0
    if not os.environ.get("BRAINTRUST_API_KEY"):
        print("BRAINTRUST_API_KEY is not set; use --dry-run to preview.", file=sys.stderr)
        return 2
    import braintrust
    ds = braintrust.init_dataset(project=PROJECT, name=DATASET)
    for r in data:
        ds.insert(**r)
    ds.flush()
    print(f"upserted {len(data)} rows into {PROJECT}/{DATASET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
