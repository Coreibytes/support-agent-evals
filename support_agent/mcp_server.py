"""A minimal Model Context Protocol server over stdio (JSON-RPC 2.0).

Exposes the same registry the agent uses, with the same policy engine in front of every
`tools/call`. The caller's identity comes from the environment the operator starts the
server with (MCP_PRINCIPAL_SUBJECT / MCP_PRINCIPAL_ROLE / MCP_PRINCIPAL_EMAIL), never
from the request body, so a client cannot escalate its own privileges.

Methods: initialize, tools/list, tools/call, ping. Stateless; one JSON object per line.
"""
from __future__ import annotations

import json
import os
import sys

from .audit import AuditLog
from .config import roles, runtime_dir
from .knowledge import KnowledgeBase
from .policy import PolicyEngine
from .tools import SchemaError, Store, ToolError, build_registry
from .types import Effect, Principal, RiskTier

PROTOCOL_VERSION = "2025-06-18"


class MCPServer:
    def __init__(self, store: Store | None = None, principal: Principal | None = None, audit: AuditLog | None = None):
        self.store = store or Store()
        self.registry = build_registry(self.store, KnowledgeBase())
        self.policy = PolicyEngine()
        self.audit = audit or AuditLog()
        self.principal = principal or Principal(os.environ.get("MCP_PRINCIPAL_SUBJECT", "mcp-client"),
                                                os.environ.get("MCP_PRINCIPAL_ROLE", "auditor"),
                                                os.environ.get("MCP_PRINCIPAL_EMAIL"))

    def _allowed(self) -> set[str]:
        return set(roles()["roles"].get(self.principal.role, {}).get("tools", []))

    def handle(self, req: dict) -> dict | None:
        rid, method, params = req.get("id"), req.get("method"), req.get("params") or {}
        if method == "initialize":
            return self._ok(rid, {"protocolVersion": PROTOCOL_VERSION, "capabilities": {"tools": {"listChanged": False}},
                                  "serverInfo": {"name": "northlight-support-tools", "version": "2.0.0"}})
        if method == "notifications/initialized":
            return None
        if method == "ping":
            return self._ok(rid, {})
        if method == "tools/list":
            return self._ok(rid, self.registry.mcp_list(self._allowed()))
        if method == "tools/call":
            return self._call(rid, params.get("name", ""), params.get("arguments") or {})
        return self._err(rid, -32601, f"method not found: {method}")

    def _call(self, rid, name: str, args: dict) -> dict:
        try:
            spec = self.registry.validate_call(name, args)
        except SchemaError as e:
            return self._err(rid, -32602, str(e))
        context = {}
        if spec.scope_arg and spec.scope_arg in args:
            context["record_email"] = args[spec.scope_arg]
        if spec.risk is RiskTier.money:
            o = self.store.get(args.get("order_id", ""))
            context["eligibility"] = self.store.eligibility(o) if o and o.email.lower() == args.get("email", "").lower() else {"eligible": False, "reasons": ["no such order"], "max_refund": 0}
            context["refunds_last_30_days"] = self.store.refunds_last_30_days(o.email) if o else 0
            if args.get("approval_id"):
                context["approval_id"] = args["approval_id"]
        d = self.policy.evaluate(self.principal, name, spec.risk, args, context)
        self.audit.append("mcp.tools/call", self.principal.subject, tool=name, effect=d.effect.value, rule=d.rule)
        if d.effect is Effect.deny:
            return self._ok(rid, {"content": [{"type": "text", "text": json.dumps({"error": d.reason, "rule": d.rule})}], "isError": True})
        if d.effect is Effect.require_approval:
            return self._ok(rid, {"content": [{"type": "text", "text": json.dumps({"status": "pending_approval", "approval_id": d.approval_id})}], "isError": False})
        try:
            out = spec.handler(**args)
            out.pop("_untrusted_fields", None)
            return self._ok(rid, {"content": [{"type": "text", "text": json.dumps(out)}], "isError": False})
        except ToolError as e:
            return self._ok(rid, {"content": [{"type": "text", "text": json.dumps({"error": str(e)})}], "isError": True})

    @staticmethod
    def _ok(rid, result):
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    @staticmethod
    def _err(rid, code, msg):
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": msg}}


def serve(stdin=sys.stdin, stdout=sys.stdout):
    server = MCPServer(audit=AuditLog(runtime_dir() / "audit.jsonl"))
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            resp = server.handle(json.loads(line))
        except json.JSONDecodeError:
            resp = server._err(None, -32700, "parse error")
        if resp is not None:
            stdout.write(json.dumps(resp) + "\n"); stdout.flush()


if __name__ == "__main__":
    serve()
