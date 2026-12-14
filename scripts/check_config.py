"""Fail fast on a bad config change: every role tool exists, thresholds are ordered, knowledge chunks parse."""
import sys

from support_agent.config import models, policy, roles
from support_agent.knowledge import KnowledgeBase
from support_agent.tools import Store, build_registry

errors = []
reg = build_registry(Store())
for name, role in roles()["roles"].items():
    for t in role["tools"]:
        if t not in reg.names() and t != "approve_request":
            errors.append(f"role {name} grants unknown tool {t}")
r = policy()["refund"]
if not (0 < r["supervisor_approval_above_usd"] <= r["self_service_cap_usd"]):
    errors.append("supervisor threshold must be positive and at most the self-service cap")
if policy()["budgets"]["max_turns"] < 2:
    errors.append("max_turns must allow at least one tool round-trip")
m = models()
for tier in ("fast", "strong"):
    if tier not in m["tiers"]:
        errors.append(f"models.json missing tier {tier}")
for tier, chain in m["routing"]["fallback_chain"].items():
    if chain[-1] != "deterministic":
        errors.append(f"fallback chain for {tier} must end in 'deterministic'")
if len(KnowledgeBase().chunks) < 5:
    errors.append("knowledge base has too few chunks; did the markdown change shape?")
print("\n".join(errors) if errors else f"config ok: {len(reg.names())} tools, {len(roles()['roles'])} roles, {len(KnowledgeBase().chunks)} knowledge chunks")
sys.exit(1 if errors else 0)
