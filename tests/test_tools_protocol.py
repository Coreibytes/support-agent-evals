import pytest

from support_agent.knowledge import KnowledgeBase
from support_agent.tools import SchemaError, Store, build_registry
from support_agent.tools.protocol import validate
from tests.conftest import TODAY


def test_schema_validation_rejects_bad_args():
    reg = build_registry(Store(TODAY))
    with pytest.raises(SchemaError):
        reg.validate_call("issue_refund", {"order_id": "1001", "email": "j@x.com", "amount": "89", "reason": "r"})
    with pytest.raises(SchemaError):
        reg.validate_call("issue_refund", {"order_id": "1001", "email": "j@x.com", "amount": -1, "reason": "r"})
    with pytest.raises(SchemaError):
        reg.validate_call("lookup_order", {"order_id": "1001", "email": "j@x.com", "extra": 1})
    with pytest.raises(SchemaError):
        reg.validate_call("nope", {})
    with pytest.raises(SchemaError):
        validate({"type": "integer"}, True)


def test_mcp_and_model_shapes():
    reg = build_registry(Store(TODAY))
    mcp = reg.mcp_list({"issue_refund", "lookup_order"})["tools"]
    by = {t["name"]: t for t in mcp}
    assert by["issue_refund"]["annotations"]["destructiveHint"] and by["lookup_order"]["annotations"]["readOnlyHint"]
    assert all(s["strict"] and s["input_schema"]["additionalProperties"] is False for s in reg.model_schemas())


def test_store_rules():
    s = Store(TODAY)
    assert s.eligibility(s.get("1001"))["eligible"]
    assert not s.eligibility(s.get("1004"))["eligible"]      # 45 days
    assert not s.eligibility(s.get("1003"))["eligible"]      # over cap
    assert not s.eligibility(s.get("1002"))["eligible"]      # shipped
    assert not s.eligibility(s.get("1005"))["eligible"]      # fully refunded
    assert s.refunds_last_30_days("kim@example.com") == 2


def test_knowledge_search_cites_chunks():
    kb = KnowledgeBase()
    top = kb.search("how many days do I have to return a delivered order")[0][0]
    assert top.doc == "returns_policy" and kb.get(top.id) is top
