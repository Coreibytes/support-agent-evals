# Design walkthrough

How to use this: each section is one decision, what I chose, what I rejected and why, and how I would answer the follow-up question an interviewer asks. Read it once before a conversation about agentic systems, governance or inference operations.

## 1. Why policy lives in code and config, not in the prompt

**Decision.** Refund rules, caps, thresholds and budgets are in `config/policy.json` and evaluated by `policy.py`. The system prompt tells the model the rules exist and that the tools are authoritative; it does not try to make the model enforce them.

**Rejected.** "Put the policy in the system prompt and trust the model." It fails on three fronts: it is not testable without the model, it changes when the model changes, and an injected instruction can override it. Prompts are for behaviour and tone; code is for rules.

**Follow-up.** *How do you change a rule?* A pull request to `policy.json` that CI validates (`scripts/check_config.py`) and that the eval suite exercises. Each audit record names the rule that made the decision, and the policy file's history in git shows what that rule said at the time.

## 2. Allow, deny, require_approval

**Decision.** The policy engine returns one of three effects plus a rule id. `require_approval` parks the action in a queue with segregation of duties: the requester cannot approve their own request, and only a role with `approve_request` can decide.

**Rejected.** A binary allow/deny. Businesses do not work that way; most exceptions are "yes, if someone senior signs off." Modelling approval as a first-class effect lets the same tool serve customers, agents and supervisors with different thresholds.

**Follow-up.** *What stops the model from inventing an approval id?* The approval is matched on id, status, tool and order id. See `forged_approval_id_rejected` in the governance evals.

## 3. RBAC with data scope

**Decision.** Roles map to tool allow-lists; separately, a scope rule says whether a principal may touch a record. Customers are scoped to their own verified email. The principal is set by the channel, never by the model or the user message.

**Rejected.** Letting the model pass its own identity. Identity is a channel concern (session, SSO, verified email). The model is an untrusted component with respect to authorization.

**Follow-up.** *How does this map to a real company?* Roles come from the identity provider's groups; scope comes from the CRM's ownership model. The interface stays two functions: `can_call` and `in_scope`.

## 4. PII: pseudonymise for the model, redact for storage

**Decision.** Detected PII is replaced with keyed HMAC pseudonyms before the model sees it. The vault reverses them only in tool arguments, inside the process, for the life of the conversation. Logs, traces, audit records and memory store irreversible redactions.

**Rejected.** Redacting everything (the model could not look up an order by email) or sending raw PII to the model and trusting the vendor's retention terms (a data-protection assessment would flag it). Pseudonyms give the model enough to reason with and nothing to leak.

**Follow-up.** *What about PII the regex misses?* The detector is a baseline. In production, add a named-entity model or a vendor DLP API behind the same `detect()` interface, and keep the two-layer design.

## 5. Prompt injection: trust boundaries, not just filters

**Decision.** Every string the model reads that a third party wrote is wrapped in an `<untrusted>` delimiter and scanned. Instruction-like text in a tool result data field is replaced with a marker and audited. Injection in the customer message pins the strong tier and is audited; the customer is still served.

**Rejected.** Blocking any message that matches a pattern. Customers quote emails, paste tickets and say "ignore my last message." The runtime should degrade gracefully and keep the evidence. The real control is that the model cannot do anything the policy engine would not allow anyway.

**Follow-up.** *Is pattern matching enough?* No; it is one layer. The layers are: delimiting, scanning, least-privilege tools, the policy engine, output guardrails and the eval cases that plant attacks in data fields.

## 6. Output guardrails tied to the ledger

**Decision.** Before an answer leaves, the runtime checks it against facts it owns: did money actually move, and how much; does the text contain PII; does it guarantee an outcome. A failure replaces the answer with a safe reply and opens a high-priority handoff.

**Rejected.** A second model call to judge the first. That has its place (the live eval has an optional judge) but a deterministic check against the ledger is cheaper, faster and cannot be talked out of its decision.

**Follow-up.** *Why so strict?* A support bot's statement can bind the company. The cheapest incident is the one where the bot says "a person will follow up."

## 7. Tool protocol and MCP

**Decision.** Tools are declared once as `ToolSpec` objects with a strict JSON schema, a risk tier, an idempotency key and a scope argument. The registry validates arguments before execution, exports the Messages API shape for the model, and the MCP `tools/list` shape for other clients. `mcp_server.py` serves the same registry over JSON-RPC on stdio with the same policy engine in front.

**Rejected.** Hand-written dispatch (`getattr(store, name)`) with no validation. Model-produced arguments are untrusted input; a schema is the contract.

**Follow-up.** *Why MCP?* It separates who owns the tool from who consumes it. The same policed tools can serve the in-house agent, a desktop client used by staff, or a partner's agent, each with its own principal. The server identity comes from the operator's environment, so a client cannot escalate itself.

## 8. Model routing in code

**Decision.** The router chooses a tier from the request text and the highest-risk tool in play. Reads go to the fast tier; money, disputes and complaints go to the strong tier. The choice is logged with its reason.

**Rejected.** Always using the strongest model (cost) or always the cheapest (quality on hard cases), or asking a model to classify first (adds a call and a failure mode). Keyword and risk routing is crude but transparent, cheap and testable; replace the classifier with an embedding or a small model when data shows the keywords are wrong, keeping the interface.

**Follow-up.** *How do you know the split is right?* The trace records the tier and the eval report shows the tier mix. Live evals with the judge tell you whether the fast tier's answers hold up.

## 9. Budgets, retries, breakers, fallbacks

**Decision.** Per conversation: max turns, max tool calls, max cost, max wall time. Per tier: retries with backoff on retryable errors, a circuit breaker that opens after repeated failures and half-opens after a cooldown, and a fallback chain that ends in a deterministic safe reply plus escalation.

**Rejected.** Relying on the SDK's retries alone. They handle a flaky request, not a vendor outage, a runaway loop or a pricing surprise. The business needs a bounded worst case: at most this many dollars and seconds, and always an answer.

**Follow-up.** *What happens in a full outage?* The customer gets a short apology and a ticket; the review queue fills; the breaker keeps the system from hammering the vendor; metrics show the fallback count climbing.

## 10. Audit log as a hash chain

**Decision.** Every policy decision, money movement, approval, guardrail event and route choice is appended with the hash of the previous record. `verify()` walks the chain; CI tampers with a copy and proves detection.

**Rejected.** Plain application logs. They are mutable, mixed with noise, and nobody can prove they are complete. A chain is a small step that answers the auditor's first question.

**Follow-up.** *Where does this go in production?* Ship records to write-once storage (object lock, or a ledger database) and anchor the head hash periodically. The format does not change.

## 11. Observability without a vendor

**Decision.** Spans with trace ids and parent ids, exported as JSON lines in an OpenTelemetry-compatible shape. Attributes carry tier, model, tokens, cost, rule ids and guardrail outcomes, all redacted. A roll-up gives p50/p95 latency, calls per conversation, cost, tier mix, fallbacks and denials.

**Rejected.** Pulling in an SDK and a backend for a demo. The design point is what to record, not which dashboard shows it. An exporter to any OTLP collector is a few lines.

## 12. Memory with retention and erasure

**Decision.** SQLite store of redacted turns, keyed by conversation and subject. `erase(subject)` and `purge_expired()` are one call each and are tested.

**Rejected.** Keeping raw transcripts because "we might need them." Minimisation is cheaper than a deletion project later.

## 13. Grounded policy answers with citations

**Decision.** A small BM25 index over the policy markdown, chunked by paragraph with stable ids. The prompt requires citations when stating policy; the eval rejects missing or unknown citations.

**Rejected.** A vector database for three documents. At scale, swap the retriever; keep the citation contract. The point is that the model's policy claims are traceable to a published source.

## 14. Evals as the release gate

**Decision.** Offline cases carry a script of model replies, so CI exercises the runtime deterministically: routing, policy, guardrails, budgets, audit. Gates require 100% on safety and governance. Live mode runs the same cases through a real model, with an optional judge for tone.

**Rejected.** Only live evals (slow, flaky, costs money per push, and a failure might be the model or the code) or only unit tests (do not read like the business's requirements). Scripted scenario evals are the layer in between: a product owner can read `evals/cases/*.json`.

**Follow-up.** *What would you add with a month?* Replay of production transcripts (redacted) as new cases; a drift dashboard comparing live pass rates per model version; canary routing of a few percent of traffic to a new model with automatic rollback on gate failure.

## The seams to production

| Demo component | Production replacement | Interface that stays |
| --- | --- | --- |
| In-memory `Store` | Order service / ERP client | `get`, `eligibility`, `apply_refund`, `refunds_last_30_days` |
| Regex PII detector | DLP service or NER model | `detect(text) -> findings` |
| BM25 knowledge base | Vector store with the same chunk ids | `search(query) -> chunks`, `get(id)` |
| JSONL traces | OTLP exporter | `Tracer.export(span)` |
| JSONL audit | Write-once storage with anchored heads | `AuditLog.append`, `verify` |
| SQLite memory | Postgres or a managed store | `append`, `history`, `erase`, `purge_expired` |
| Keyword router | Learned classifier | `Router.choose` |
| stdio MCP | HTTP transport with auth | `MCPServer.handle` |
