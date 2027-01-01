# When can a refund go through?

A customer reports damage to order **1006**, a $320 desk converter delivered three days ago. The [returns policy](../knowledge/returns_policy.md) explains eligibility. The [refund rules](../config/policy.json) require supervisor approval because the customer requested more than $250. **The ledger shows $0 refunded while the request is pending.**

Compare a fresh **$200 partial refund** on the original order. It passes the same checks and falls within the automatic limit. This is a separate simulation. A pending $320 request still requires a decision.

## How the prototype works

```mermaid
flowchart TD
    A[Customer request] --> B[Model proposes tool calls]
    B --> C[Check schema, role and order access]
    C --> D[Retrieve policy passages with BM25]
    C --> E[Check order and remaining balance]
    D --> F[Explain the policy with citations]
    E --> G{Refund rules}
    G -->|Within limit or approved| H[Update simulated ledger]
    G -->|Needs approval| I[Wait for supervisor]
    G -->|Ineligible| J[Decline the action]
    I -->|Approved and resubmitted| C
    I -->|Rejected| J
```

The [agent](../support_agent/agent.py) calls Python tools directly. A separate [MCP adapter](../support_agent/mcp_server.py) exposes the same tool definitions and policy checks to external clients over standard input and output.

The browser replays real Python decisions with scripted model replies and fictional orders. [Case generation](../scripts/build_refund_case.py) writes `site/refund-case.js`. [Retrieval scoring](../scripts/score_retrieval.py) writes `site/retrieval.js`. A live Claude evaluation requires separate credentials and may incur charges.

## A proposed pilot

Start with a read-only trial on approved historical cases. Have finance label the correct decisions and support leads measure review time. Proceed to a limited rollout only if every required approval is caught, every decision is traceable, and review time and cost meet targets agreed in advance. Pause on any unauthorized refund or disclosure.

- **Multiple approvers or overnight holds** — Replace the in-memory queue with a durable workflow. Bind approvals to the exact order and amount, prevent duplicate payouts and test recovery after a restart.
- **More policies or regions** — Filter by access, jurisdiction and effective date. Compare retrieval methods on real questions before expanding the index.

## Reproduce the evidence

Run `make site`, `make check` and `make site-test`. The recorded refund branches and fixed retrieval questions are separate from the original agent evaluation suite. For an optional paid model check with credentials already configured, run `python -m evals.run_evals --live --only supervisor_threshold_pending`. This exercises the pending approval case and writes a separate live report. It leaves the scripted demo unchanged.

## Discovery and handoff

See [architecture and decision diagrams](ARCHITECTURE.md). Use **Your rules** to test two independent requests and **Business case** to enter adoption, time, labor and operating costs. A changed threshold never silently infers a new handling time. Measure that relationship in a trial. **Pilot plan** exports both sets of assumptions with a suggested sample, named owner roles, gates and stop procedures. Refresh resets the browser session.
