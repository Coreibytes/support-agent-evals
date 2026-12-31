# Northlight support agent: a governed, observable tool-calling agent with evals in CI

**Portfolio demo by Habib Ferdous, December 2026.** The store, customers and orders are fictional. Nothing here is a client's data or a client's number. What it shows is how I build an agent that a business can actually put in front of customers: policy enforced in code, money and personal data under control, every decision explainable, cost and outages handled, and a regression suite that blocks the merge when safety slips.

[![ci](https://github.com/Coreibytes/support-agent-evals/actions/workflows/ci.yml/badge.svg)](https://github.com/Coreibytes/support-agent-evals/actions/workflows/ci.yml)

**Demo page:** [coreibytes.github.io/support-agent-evals](https://coreibytes.github.io/support-agent-evals/). Replay the 39 recorded conversations, try the refund rules and tamper with an audit log in your browser. The model replies are scripted and the store is made up. The page's source is in `site/`.

## The two-minute case study

**Scenario.** Northlight Supply, an online store, wants a support assistant that can look up orders, issue refunds and answer policy questions, with humans handling everything else. Refunds move real money, so finance wants limits and an audit trail. Legal wants no personal data in model logs and no promises the company did not make. Operations wants it to keep working when the model vendor has a bad day, and wants to know what it costs.

**What the agent does.** A customer (or a staff member using it as a copilot) sends a message. The runtime pseudonymises personal data, routes the request to a cheap or a strong model tier, lets the model propose tool calls, and runs each call only after schema validation, role and scope checks and a policy decision. Refunds under the supervisor threshold go through; above it they park in an approval queue with segregation of duties. Anything refused, risky or unresolved becomes a structured handoff to a person. The final answer is checked before it leaves: no personal data, no refund claims the ledger did not make.

**What makes it enterprise-grade** (each line maps to a module you can read in a minute):

| Concern | What is built | Where |
| --- | --- | --- |
| Policy as code | Refund window, caps, supervisor threshold, velocity limit, budgets in one reviewed config file; every decision names its rule id | `config/policy.json`, `support_agent/policy.py` |
| RBAC and data scope | Four roles with tool allow-lists; customers reach only their own orders; the model never chooses who it is | `config/roles.json`, `support_agent/rbac.py` |
| Human in the loop | Approval queue with segregation of duties (requester cannot approve), structured handoff packets with SLA priority | `policy.py`, `escalation.py` |
| PII handling | Detection (email, phone, SSN, Luhn-checked cards), reversible pseudonyms for the model, irreversible redaction for logs, memory and traces; right-to-erasure and retention purge | `pii.py`, `memory.py` |
| Prompt-injection defence | Untrusted text (customer messages, order notes, tool results) is delimited and scanned; instruction-like text in data fields is removed before the model sees it | `guardrails.py`, `agent.py` |
| Output guardrails | Answers are blocked if they leak PII, claim a refund the ledger did not move, state the wrong amount, or guarantee money | `guardrails.py` |
| Tool protocol | Typed tool specs with risk tiers, strict JSON schemas validated before execution, idempotency keys, and an MCP-shaped `tools/list` and `tools/call` served over stdio | `tools/protocol.py`, `mcp_server.py` |
| Model routing and cost | Fast tier for reads, strong tier for money and complaints; per-call pricing; per-conversation budgets for cost, turns, tool calls and wall time | `inference/router.py`, `config/models.json` |
| Resilience | Retries with backoff, circuit breaker per tier, fallback chain ending in a deterministic safe reply plus escalation, refusal handling | `inference/router.py`, `agent.py` |
| Audit | Append-only hash-chained log; tampering breaks verification; CI runs a tamper self-test | `audit.py`, `scripts/audit_selftest.py` |
| Observability | Trace per conversation with spans for model calls, tool calls, policy decisions and guardrails, exported in an OpenTelemetry-compatible JSON shape; latency, cost and tier-mix roll-up | `telemetry.py`, `cli.py metrics` |
| Grounded policy answers | BM25 retrieval over the policy docs with citation ids; the eval rejects uncited or wrongly cited policy answers | `knowledge.py`, `knowledge/` |
| Evals in CI | 39 scripted cases across functional, safety, governance and resilience; gates fail the build below 100% on safety and governance; optional live run with an LLM judge | `evals/`, `.github/workflows/ci.yml` |

**How a request flows.**

```
channel authenticates -> Principal (subject, role, verified email)
        |
        v
 input guardrail + PII pseudonymise        <- customer text is data, not instructions
        |
        v
 router picks tier (fast | strong) ---- circuit breaker, retries, fallback chain, cost ledger
        |
        v
 model proposes tool calls
        |  for each call:
        |    schema validate -> RBAC (role, scope) -> policy engine (allow | deny | require_approval)
        |    -> idempotency -> execute -> scrub PII, neutralise injected text -> audit record
        v
 output guardrail (no PII, no false money claims) -> answer, or safe reply + human handoff
        |
        v
 audit log (hash chain) · trace (spans) · memory (redacted, retention, erasure) · review queue
```

**What the eval proves.** `python -m evals.run_evals` runs every case deterministically with scripted model replies, so CI tests the runtime rather than the model's mood. Examples: a planted instruction in an order note never reaches the model; a card number typed by a customer never reaches the model; a customer cannot read another customer's order; a $320 refund waits for a supervisor and a forged approval id is rejected; a third refund in 30 days is stopped; a model that says "I've refunded $150" when the ledger moved $89 is blocked and the conversation goes to a person; when both model tiers are down the customer still gets a safe reply and a ticket. The same cases run against a real model with `--live`.

## Run it

```
pip install -r requirements.txt
make check                      # lint, 29 unit tests, 39 evals with gates, config and audit self-tests, demo page data is current. No API key needed.
make site                       # re-record the demo page's data from the real agent (after changing policy, config or eval cases)
make site-test                  # the demo page's in-browser rules against the Python (needs Node 18 or newer)
python -m evals.run_evals       # eval report -> evals/report.md
ANTHROPIC_API_KEY=... python -m support_agent.cli chat "The lamp on order 1001 arrived broken. jane@example.com"
python -m support_agent.cli metrics        # latency / cost / tier mix from .runtime/traces.jsonl
python -m support_agent.cli verify-audit   # hash-chain check on .runtime/audit.jsonl
make mcp                                   # serve the tools over MCP (stdio) as a tier-1 agent
```

The runtime has no third-party dependencies. The model provider is one class with one method (`inference/anthropic_provider.py`); any other provider is a drop-in.

## Real-life implications this design answers

- **A chatbot's promise binds the company.** The output guardrail refuses answers that promise money the ledger did not move, and policy answers must cite the published policy. The model cannot invent a refund policy.
- **Refunds are a financial control.** Limits, a supervisor threshold with segregation of duties, idempotent execution and a tamper-evident audit log give finance what an auditor asks for.
- **Personal data in logs is a breach waiting to happen.** The model sees pseudonyms, tools see real values, storage sees redactions. Erasure and retention are one call each.
- **Tool results are an attack surface.** Order notes, tickets and documents are written by third parties. They are wrapped as untrusted and scanned; instruction-like content is removed and logged.
- **Vendors have outages and prices change.** Routing, budgets, breakers and a deterministic fallback keep the service up and the bill bounded. Prices live in config, not code.
- **Nobody ships what they cannot measure.** Every conversation has a trace, a cost and a set of rule ids. The eval suite is the regression test; the gates are the release criteria.

## Reading order

1. `docs/DESIGN_WALKTHROUGH.md`: every design decision, the alternative considered, and the trade-off.
2. `docs/threat_model.md`: what can go wrong and which control covers it.
3. `docs/adr/`: short architecture decision records.
4. `docs/runbook.md`: operating it (budgets, breaker trips, approvals, erasure requests, incident steps).
5. `evals/report.md`: the latest offline run.

## Honest scope

This is a demo, not a product. The order store is in memory, the retriever is BM25 over three markdown files, the MCP server speaks the core methods only, and the live eval judge is a single prompt. Each of those has a clear seam to the production version, named in the walkthrough. Offline eval cost figures are simulated from scripted token counts; only the live report carries real spend.
