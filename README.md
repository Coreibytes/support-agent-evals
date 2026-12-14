# Support agent with tool calling, human escalation and evals

Portfolio demo, December 2026. Built by Habib Ferdous to show how I ship an agent that is safe to put in front of customers: every money-moving action is policy-gated, anything the agent cannot resolve goes to a person with a structured handoff, and a regression eval set runs in CI.

## What it does

A customer-support agent for an e-commerce store. The model (Claude) answers questions by calling tools:

| Tool | Purpose | Guardrail |
| --- | --- | --- |
| `lookup_order` | Fetch an order by id and customer email | Email must match the order |
| `check_refund_eligibility` | Apply the refund policy in code, not in the prompt | 30-day window, delivered orders only, cap per order |
| `issue_refund` | Issue a refund | Refuses if not eligible, over the cap, or already refunded (idempotent) |
| `escalate_to_human` | Hand off to a person | Required for anything outside policy, angry customers, or low confidence |

The agent loop (`support_agent/agent.py`) is model-agnostic: `AnthropicModel` talks to the Claude API; `ScriptedModel` replays a fixed sequence of tool calls so the loop, the guardrails and the evals run deterministically without an API key.

## Evals

`evals/cases.json` holds 12 scenarios with expected outcomes: which tool must be called, whether a refund may be issued, whether escalation is required, and phrases the final answer must or must not contain. `python -m evals.run_evals` runs them and writes `evals/report.md` with pass/fail per case and the tool trace.

- Offline mode (default): uses `ScriptedModel` and checks the guardrails and loop. This is what CI runs.
- Live mode: `python -m evals.run_evals --live` uses the Claude API and grades the model's behaviour against the same expectations.

## Run it

```
pip install -r requirements.txt
pytest                      # unit tests for guardrails and loop
python -m evals.run_evals   # eval report, offline
ANTHROPIC_API_KEY=... python -m evals.run_evals --live
ANTHROPIC_API_KEY=... python -m support_agent.cli "Where is my order 1002? jane@example.com"
```

## What I would add for production

Conversation memory in a store, a cost and latency log per turn, a human review queue for escalations, and a nightly live eval run that fails the build if the pass rate drops.
