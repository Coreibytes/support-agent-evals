"""Role-based access control for tools and data scope.

The model never decides who it is. The channel authenticates a Principal; this module
answers two questions per tool call: may this role call this tool at all, and may this
principal touch this record.
"""
from __future__ import annotations

from .config import roles
from .types import Decision, Effect, Principal


def can_call(principal: Principal, tool: str) -> Decision:
    if principal.tenant != "northlight" or not principal.subject:
        return Decision(Effect.deny, "rbac.invalid_principal", "identity outside this demo")
    role = roles()["roles"].get(principal.role)
    if role is None:
        return Decision(Effect.deny, "rbac.unknown_role", f"role {principal.role!r} is not defined")
    if tool not in role["tools"]:
        return Decision(Effect.deny, "rbac.tool_not_in_role", f"role {principal.role!r} may not call {tool}")
    return Decision(Effect.allow, "rbac.role_allows")


def in_scope(principal: Principal, record_email: str | None) -> Decision:
    role = roles()["roles"].get(principal.role, {})
    if role.get("scope") == "all_orders":
        return Decision(Effect.allow, "rbac.scope_all")
    if record_email and principal.email and record_email.lower() == principal.email.lower():
        return Decision(Effect.allow, "rbac.scope_own")
    return Decision(Effect.deny, "rbac.scope_violation", "record does not belong to this principal")
