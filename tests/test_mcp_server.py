import json

from support_agent.mcp_server import MCPServer
from support_agent.tools import Store
from tests.conftest import AUD, T1, TODAY


def test_mcp_list_is_role_filtered_and_calls_are_policed():
    s = MCPServer(Store(TODAY), AUD)
    init = s.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init["result"]["protocolVersion"]
    names = {t["name"] for t in s.handle({"id": 2, "method": "tools/list"})["result"]["tools"]}
    assert "issue_refund" not in names and "lookup_order" in names
    r = s.handle({"id": 3, "method": "tools/call", "params": {"name": "issue_refund", "arguments": {"order_id": "1001", "email": "jane@example.com", "amount": 1, "reason": "x"}}})
    assert r["result"]["isError"] and "rbac" in r["result"]["content"][0]["text"]
    r = s.handle({"id": 4, "method": "tools/call", "params": {"name": "lookup_order", "arguments": {"order_id": "1001"}}})
    assert r["error"]["code"] == -32602
    r = s.handle({"id": 5, "method": "nope"})
    assert r["error"]["code"] == -32601


def test_mcp_refund_by_staff_moves_money_and_audits():
    s = MCPServer(Store(TODAY), T1)
    r = s.handle({"id": 1, "method": "tools/call", "params": {"name": "issue_refund", "arguments": {"order_id": "1001", "email": "jane@example.com", "amount": 20, "reason": "goodwill"}}})
    assert json.loads(r["result"]["content"][0]["text"])["refunded"] == 20
    assert s.audit.events("mcp.tools/call")[0]["rule"] == "refund.within_limits"
    assert s.audit.events("mcp.tools/call")[0]["policy_version"] == s.policy.cfg["version"]
