# ADR 0001: Business policy is enforced in code, not in the prompt

Status: accepted · Date: 2026-12-14

Context: refund rules must be testable, versioned and immune to prompt injection.
Decision: rules live in `config/policy.json`, are evaluated by `policy.py`, and every decision carries a rule id into the audit log.
Consequences: policy changes are pull requests with CI; the prompt only describes behaviour. Cost: two places to keep in sync (the prompt's description and the config), mitigated by the evals.
