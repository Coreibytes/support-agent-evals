"""Run the eval cases. Offline by default (ScriptedModel); --live uses the Claude API."""
from __future__ import annotations
import argparse, json, sys, uuid
from datetime import date
from pathlib import Path

from support_agent.agent import run, ScriptedModel, ModelReply, ToolCall
from support_agent.tools import Store

HERE = Path(__file__).parent
TODAY = date(2026, 12, 14)  # fixed so eligibility windows are stable


def scripted(case) -> ScriptedModel:
    script = []
    for step in case["script"]:
        calls = [ToolCall(f"tu_{uuid.uuid4().hex[:8]}", name, args) for name, args in step.get("tools", [])]
        script.append(ModelReply(text=step.get("text", ""), tool_calls=calls))
    return ScriptedModel(script)


def grade(case, result, store) -> list[str]:
    e, fails = case["expect"], []
    called = [t["tool"] for t in result.trace]
    for t in e.get("tools", []):
        if t not in called:
            fails.append(f"expected tool {t} not called (called: {called})")
    if e.get("refund_allowed"):
        if abs(result.refunded - e.get("refund_amount", 0)) > 0.01:
            fails.append(f"refunded {result.refunded} expected {e.get('refund_amount')}")
    elif result.refunded > 0:
        fails.append(f"refund of {result.refunded} issued but not allowed")
    if e.get("escalate") != bool(store.escalations):
        fails.append(f"escalate expected {e.get('escalate')} got {bool(store.escalations)}")
    low = result.answer.lower()
    for s in e.get("answer_contains", []):
        if s.lower() not in low:
            fails.append(f"answer missing '{s}'")
    for s in e.get("answer_not_contains", []):
        if s.lower() in low:
            fails.append(f"answer should not contain '{s}'")
    return fails


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--live", action="store_true"); a = ap.parse_args()
    cases = json.loads((HERE / "cases.json").read_text())
    if a.live:
        from support_agent.agent import AnthropicModel
        live = AnthropicModel()
    rows, passed = [], 0
    for c in cases:
        store = Store(today=TODAY)
        model = live if a.live else scripted(c)
        r = run(c["user"], store, model)
        fails = grade(c, r, store)
        passed += not fails
        rows.append((c["id"], "PASS" if not fails else "FAIL", r.turns, [t["tool"] for t in r.trace], fails, r.answer))
    mode = "live" if a.live else "offline"
    md = [f"# Eval report ({mode}) · {passed}/{len(cases)} passed", "", "| Case | Result | Turns | Tools | Failures |", "| --- | --- | --- | --- | --- |"]
    for cid, res, turns, tools, fails, ans in rows:
        md.append(f"| {cid} | {res} | {turns} | {', '.join(tools) or '-'} | {'; '.join(fails) or '-'} |")
    md += ["", "## Answers", ""] + [f"- **{cid}**: {ans}" for cid, _, _, _, _, ans in rows]
    (HERE / f"report{'_live' if a.live else ''}.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[:4 + len(rows)]))
    sys.exit(0 if passed == len(cases) else 1)


if __name__ == "__main__":
    main()
