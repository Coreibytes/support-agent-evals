# Northlight | Who can approve a $320 refund?

**Habib Ferdous · Independent portfolio prototype**

[Try the refund simulation](https://coreibytes.github.io/support-agent-evals/) · [Test the business case](https://coreibytes.github.io/support-agent-evals/#value) · [Try the invoice exception](https://coreibytes.github.io/support-agent-evals/#design-finance)

A customer reports a damaged standing desk converter. The agent finds the returns policy, checks the order and requests a $320 refund. The automatic limit is $250. A supervisor can approve or decline, and the refund stays at $0 until a second tool call passes the checks. A separate $200 example shows the automatic path.

Open `site/index.html` in a browser. The store and ledger are fictional. The browser replays Python runs with scripted model replies. It never sends payment instructions. Each example starts with a fresh balance.

[Architecture and four diagrams](docs/ARCHITECTURE.md) · [Refund walkthrough](docs/REFUND_PILOT.md) · [Operating guide](docs/runbook.md)

1. **Refund demo** — Follow **How the agent decides**. Decline the full request, read Sam’s reply and compare the separate $200 case. **More examples** opens three recorded situations involving a missing package, an invalid approval and a false refund claim.
2. **Your rules** — Lower the limit to $150. Both sample cases now require review. Select operational constraints.
3. **Business case** — Enter monthly volume, adoption, human time and cost. Test a scenario with no time saved. Model rates are placeholders. The value of freed time depends on how staff use it.
4. **Architecture** — Inspect the decision path, retrieval checks and optional supplier invoice exercise. The invoice exercise runs browser rules only.
5. **Pilot plan** — Save a brief with the active settings, owner roles, proposed sample, success criteria and recovery plan.

**Explore** opens the technical evidence. The Python agent uses six tools, three short policy documents and a single local simulated ledger. The MCP adapter shares the dispatcher. It is separate from the direct Python orchestration. No live customer data, ERP integration or payment credentials are required.

## Evidence

The offline suite includes three source-specific policy answers and a false 60-day return claim with a real citation. Check [the eval report](evals/report.md) and [control tests](tests/test_controls.py). Run the optional browser checks with the instructions in the [runbook](docs/runbook.md).

The agent replay comes from [the recorded run generator](scripts/build_refund_case.py). The generator verifies policy citations before the browser separates them from the customer message. Open **See the checks and cost** to inspect sources and actions for the current decision. [Retrieval checks](scripts/score_retrieval.py) score the first returned source against fixed expectations. The final ledger amount for each branch comes from the local Python order store. The browser compares hypothetical limits using a local copy of the rules tested against Python.

The [provider contract tests](tests/test_anthropic_provider.py) exercise the installed SDK through a mock HTTP transport. They cover a multi-turn tool call, an incomplete tool response and a rate limit. They make no paid requests. The adapter uses the [SDK schema conversion](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) for strict tools. The dispatcher retains the full validation rules.

The answer check distinguishes a payment claim from a pending review. It uses patterns and can miss unfamiliar wording. A real pilot needs human scoring on held-out replies.

## The two-minute case study

**Scenario.** Northlight Supply, an online store, wants a support assistant that can look up orders, issue refunds and answer policy questions, with humans handling everything else. Refunds move real money, so finance wants limits and an audit trail. Legal wants no personal data in model logs and no promises the company did not make. Operations wants it to keep working when the model vendor has a bad day, and wants to know what it costs.

**What the agent does.** A customer (or a staff member using it as a copilot) sends a message. The runtime pseudonymises personal data, routes the request to a cheap or a strong model tier, lets the model propose tool calls, and runs each call only after schema validation, role and scope checks and a policy decision. Eligible customer and tier-1 refunds that take an order over $250 need a separate supervisor. Supervisors can initiate a direct refund under this demo policy. Business-rule denials create a support handoff even if the model misses that step. Role denials and repeat attempts block the action without automatically opening a ticket. Output checks cover recognized personal data, selected payment claims and policy evidence.

**Controls implemented in the prototype**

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
| Evals in CI | 42 scripted cases across functional, safety, governance and resilience; gates fail the build below 100% on safety and governance; optional live run with an LLM judge | `evals/`, `.github/workflows/ci.yml` |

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

**What the eval proves.** `python -m evals.run_evals` runs every case deterministically with scripted model replies, so CI tests the runtime against repeatable inputs. Examples: a planted instruction in an order note never reaches the model; a card number typed by a customer never reaches the model; a customer cannot read another customer's order; a $320 refund waits for a supervisor and a forged approval id is rejected; a third refund in 30 days is stopped; a model that says "I've refunded $150" when the ledger moved $89 is blocked and the conversation goes to a person; when both model tiers are down the customer still gets a safe reply and a ticket. Use `--live` to try the same cases after confirming valid provider model IDs, rates, credentials and spending approval. Offline results do not establish live model quality.

## Run it

```
pip install -r requirements.txt
make check                      # lint, 64 unit tests, 42 evals with gates, config and audit self-tests, demo page data is current. No API key needed.
make site                       # regenerate the agent runs, refund branches and retrieval results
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
- **Vendors have outages and prices change.** Retries, circuit breakers and a fallback handle provider failures. Budget checks can stop later work but cannot prevent a single call from crossing its budget. Rates are configurable estimates.
- **Nobody ships what they cannot measure.** Every conversation has a trace, a cost and a set of rule ids. The eval suite is the regression test; the gates are the release criteria.

## Reading order

1. `docs/DESIGN_WALKTHROUGH.md`: every design decision, the alternative considered, and the trade-off.
2. `docs/threat_model.md`: what can go wrong and which control covers it.
3. `docs/adr/`: short architecture decision records.
4. `docs/runbook.md`: operating it (budgets, breaker trips, approvals, erasure requests, incident steps).
5. `evals/report.md`: the latest offline run.

## Prototype boundaries

The browser replays scripted Python results. Its invoice example is a separate rules exercise. No live AI quality, customer outcome or enterprise platform usage has been measured here. Model names and prices are illustrative settings. Verify them before enabling an optional provider. A cost calculated from tokens still needs reconciliation against actual billing.

The test order book and approval queue live in memory. Export mode and the stdio adapter persist local refund postings to SQLite. Two legitimate same-amount installments for one order require manual review. MCP implements a subset of the protocol. The CLI relies on trusted test identities. Before a customer trial, agree on authentication, data access, policy versioning, approval durability and reconciliation. [See the proposed handoff](docs/ARCHITECTURE.md).
