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

from .agent import Agent
from .audit import AuditLog
from .config import roles, runtime_dir
from .inference.router import Router
from .pii import Vault
from .policy import PolicyEngine
from .tools import SchemaError, Store
from .types import Principal, ToolCall

PROTOCOL_VERSION = "2025-06-18"


class MCPServer:
    def __init__(self, store: Store | None = None, principal: Principal | None = None, audit: AuditLog | None = None):
        self.store = store or Store()
        self.policy = PolicyEngine()
        self.audit = audit or AuditLog()
        self.agent = Agent(self.store, Router({}), policy_engine=self.policy, audit=self.audit)
        self.registry = self.agent.registry
        self.principal = principal or Principal(os.environ.get("MCP_PRINCIPAL_SUBJECT", "mcp-client"),
                                                os.environ.get("MCP_PRINCIPAL_ROLE", "auditor"),
                                                os.environ.get("MCP_PRINCIPAL_EMAIL"))

    def _allowed(self) -> set[str]:
        return set(roles()["roles"].get(self.principal.role, {}).get("tools", []))

    def handle(self, req: dict) -> dict | None:
        if not isinstance(req, dict) or not isinstance(req.get("params", {}), dict):
            return self._err(None, -32600, "invalid request")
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
            if not isinstance(name, str):
                raise SchemaError("expected tool name")
            self.registry.validate_call(name, args)
        except SchemaError as e:
            return self._err(rid, -32602, str(e))
        trace, decisions = [], []
        cid = f"mcp-{rid}"
        out = self.agent._dispatch(ToolCall(str(rid), name, args), self.principal, Vault(), cid, cid,
                                   decisions, {}, trace)
        rule = trace[-1]["rule"]
        self.audit.append("mcp.tools/call", self.principal.subject, tool=name,
                          effect=decisions[-1]["effect"] if decisions else "deny",
                          rule=rule, policy_version=self.policy.cfg["version"])
        result = {k: v for k, v in out.items() if not k.startswith("_")}
        if "error" in result:
            result.setdefault("rule", rule)
        return self._ok(rid, {"content": [{"type": "text", "text": json.dumps(result)}],
                              "isError": "error" in result})

    @staticmethod
    def _ok(rid, result):
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    @staticmethod
    def _err(rid, code, msg):
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": msg}}


def serve(stdin=sys.stdin, stdout=sys.stdout):
    server = MCPServer(store=Store(journal=runtime_dir() / "refunds.sqlite"), audit=AuditLog(runtime_dir() / "mcp-audit.jsonl"))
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
