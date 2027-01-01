# Runbook

## Daily
- `python -m support_agent.cli metrics`: watch p95 latency, cost per conversation, fallback count, guardrail blocks and policy denials. A rising fallback count means a tier is unhealthy; a rising denial count usually means a prompt or policy change.
- `python -m support_agent.cli verify-audit`: the chain must verify. If it does not, treat it as an incident: stop writes, preserve the file, compare against the shipped copy.

## Approvals
Pending refunds above the supervisor threshold sit in `PolicyEngine.queue`. A supervisor approves with `Agent.approve(approval_id, approver)`; the requester cannot approve their own request. The customer's next turn with the approval id completes the refund.

## Erasure requests
`python -m support_agent.cli erase <subject>` removes the subject's transcripts from memory. Audit records are already redacted and are retained for the audit period.

## Changing policy
Edit `config/policy.json` in a pull request. CI validates the file, runs the evals and fails on any safety or governance regression. Bump `version` so audit records can be tied to the policy in force.

## Changing a model or prompt
1. Run `python -m evals.run_evals --live --judge` on a branch. Compare `report_live.md` with the last one.
2. Update `config/models.json` prices from the provider's price sheet.
3. Merge only when safety and governance stay at 100% and the judge mean does not drop.

## Incident: model vendor outage
The breaker opens per tier after 3 failures and retries after 60 seconds. Customers get the safe reply and a ticket. Check the review queue by priority. No action is needed to recover; confirm fallbacks drop to zero afterwards.

## Incident: guardrail block spike
Read the `guardrail.output_blocked` audit events. If the model started claiming refunds it did not make, pin the strong tier with `pin_tier="strong"` for money requests while you fix the prompt, and add the transcript as an eval case.

## Local replay and incident checks

- Run `make check` and `make site-test`. After changing a fixture, first run `make site` and review the regenerated differences. No key is needed for these checks.
- For a visual smoke test, install Playwright for Node and its Chromium browser in a test environment. Run `node tests/browser.cjs`. Set BROWSER to an alternate Chromium executable if needed.
- Export mode and stdio use `.runtime/refunds.sqlite` for local postings. They write separate audit logs. Memory and approvals have different lifetimes. Never assume a pending approval survives restart. Use one writer per audit file.
- On an interruption, stop writes, check the journal for the order and amount, reconcile the audit with the simulated balance, and send ambiguous cases to manual review. A lost approval needs a new authorized decision. Do not replay an uncertain external payment.
- Use a new isolated working directory for a clean demo. Keep credentials and runtime files out of version control. Use fictional records only.
