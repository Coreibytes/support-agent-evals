"""Use the actual SDK with an in-process HTTP transport. No external calls."""
import json

import pytest

from support_agent.agent import Agent
from support_agent.config import models
from support_agent.inference.anthropic_provider import AnthropicProvider
from support_agent.inference.provider import ProviderError
from support_agent.inference.router import Router
from support_agent.tools import SchemaError, Store
from tests.conftest import JANE, TODAY

anthropic = pytest.importorskip("anthropic")
httpx2 = pytest.importorskip("httpx2")


@pytest.fixture
def transport():
    requests, responses = [], []

    def handle(request):
        assert request.url.path == "/v1/messages"
        body = json.loads(request.content)
        requests.append(body)
        status, reason, content = responses.pop(0)
        if status != 200:
            return httpx2.Response(status, json={"type": "error", "error": {"type": "rate_limit_error", "message": "busy"}})
        return httpx2.Response(200, json={
            "id": "msg_fixture", "type": "message", "role": "assistant", "content": content,
            "model": body["model"], "stop_reason": reason, "stop_sequence": None,
            "usage": {"input_tokens": 100, "output_tokens": 12},
        })

    with httpx2.Client(transport=httpx2.MockTransport(handle), trust_env=False) as http:
        with anthropic.Anthropic(api_key="offline-test", base_url="https://test.invalid", http_client=http) as client:
            yield AnthropicProvider(client=client), requests, responses


def test_live_tool_roundtrip_and_local_constraints(transport):
    provider, requests, responses = transport
    agent = Agent(Store(TODAY), Router({"strong": provider}))
    responses.extend([
        (200, "tool_use", [{"type": "tool_use", "id": "toolu_1", "name": "issue_refund",
                            "input": {"order_id": "1001", "email": JANE.email, "amount": 89, "reason": "broken"}}]),
        (200, "end_turn", [{"type": "text", "text": "We've refunded you $89."}]),
    ])
    result = agent.run("Please refund the broken lamp.", JANE)
    assert result.refunded == 89 and result.answer == "We've refunded you $89."
    assert len(requests) == 2
    wire = next(t for t in requests[0]["tools"] if t["name"] == "issue_refund")
    assert wire["strict"] and wire["input_schema"]["additionalProperties"] is False
    amount = wire["input_schema"]["properties"]["amount"]
    assert "minimum" not in amount and "maximum" not in amount
    assert "maxLength" not in wire["input_schema"]["properties"]["email"]
    assert agent.registry.get("issue_refund").input_schema["properties"]["amount"]["minimum"] == 0.01
    with pytest.raises(SchemaError):
        agent.registry.validate_call("issue_refund", dict(order_id="1001", email=JANE.email, amount=-1, reason="broken"))
    part = requests[1]["messages"][-1]["content"][0]
    assert part["type"] == "tool_result" and part["tool_use_id"] == "toolu_1"
    assert json.loads(part["content"])["refunded"] == 89


def test_truncated_tool_never_posts(transport):
    provider, _, responses = transport
    responses.append((200, "max_tokens", [{"type": "tool_use", "id": "toolu_2", "name": "issue_refund",
                                           "input": {"order_id": "1001", "email": JANE.email, "amount": 89, "reason": "broken"}}]))
    agent = Agent(Store(TODAY), Router({"strong": provider}))
    result = agent.run("Refund my order.", JANE)
    assert result.escalated and result.refunded == 0 and not agent.audit.events("money.moved")
    assert result.cost_usd > 0


def test_no_tools_and_no_hidden_retries(transport):
    provider, requests, responses = transport
    responses.append((429, None, []))
    with pytest.raises(ProviderError) as exc:
        provider.complete(model=models()["tiers"]["fast"]["model"], system="Grade a response.",
                          messages=[{"role": "user", "content": "Grade this."}], tools=[], max_tokens=20, timeout_s=1)
    assert exc.value.retryable and len(requests) == 1 and "tools" not in requests[0]
