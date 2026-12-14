# ADR 0004: Model routing, budgets and fallbacks are runtime decisions

Status: accepted · Date: 2026-12-14

Context: cost and availability are operational concerns the model should not own.
Decision: the router picks a tier from risk and content, prices every call from config, enforces per-conversation budgets, retries, trips a circuit breaker and falls back to a deterministic reply plus escalation.
Consequences: a bounded worst case in dollars and seconds; transparent routing reasons in the trace; the classifier is replaceable behind `Router.choose`.
