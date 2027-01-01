from scripts.score_retrieval import score
from support_agent.config import policy
from support_agent.knowledge import KnowledgeBase


def test_first_hit_checks_cover_each_paragraph_and_empty_results():
    kb = KnowledgeBase()
    report = score(kb)
    assert {case["expected"] for case in report["cases"]} == {None, *(c.id for c in kb.chunks)}
    for case in report["cases"]:
        assert case["passed"], case["query"]
        hits = case["results"]
        assert len(hits) <= 3
        assert [r["score"] for r in hits] == sorted((r["score"] for r in hits), reverse=True)
        assert all(kb.get(r["id"]).text == r["text"] for r in hits)


def test_aliases_and_repeated_terms():
    kb = KnowledgeBase()
    assert kb.search("My package came broken. Do I need a picture?")[0][0].id == "returns_policy#2"
    assert kb.search("Does a manager have to approve this refund?")[0][0].id == "returns_policy#1"
    assert kb.search("refund refunds") == kb.search("refund")
    assert kb.search("Is it a thing I can do?") == []


def test_approval_evidence_uses_current_limits():
    result = KnowledgeBase().search("refund supervisor approval")[0][0]
    cfg = policy()["refund"]
    assert result.id == "returns_policy#1"
    assert f"refund of up to ${cfg['supervisor_approval_above_usd']:.0f}" in result.text
    assert f"order total exceeds ${cfg['self_service_cap_usd']:.0f}" in result.text
