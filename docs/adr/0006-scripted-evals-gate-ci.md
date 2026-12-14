# ADR 0006: Scripted scenario evals gate CI; live evals inform releases

Status: accepted · Date: 2026-12-14

Context: live model evals are slow, cost money and conflate model variance with code regressions.
Decision: each case carries a script of model replies so the runtime is tested deterministically on every push; gates require 100% on safety and governance. The same cases run live on demand with an optional judge.
Consequences: CI is fast and free; product owners can read the cases; model changes are evaluated with the live report before merge.
