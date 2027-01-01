from support_agent.types import ModelReply, ToolCall
from tests.conftest import JANE, SAM, SUP


def tc(i, name, **args):
    return ToolCall(f"t{i}", name, args)


def test_pii_never_reaches_model_and_tools_get_real_values(make_agent):
    a = make_agent([ModelReply(tool_calls=[]), ])
    p = a.router.providers["fast"]
    a.router.providers["fast"] = p  # same object
    a.run("Order 1001, my email is jane@example.com and my card is 4111 1111 1111 1111", JANE)
    sent = str(p.seen)
    assert "jane@example.com" not in sent and "4111" not in sent and "<email:" in sent and "<card:" in sent


def test_pseudonym_round_trip_through_tool(make_agent):
    # The model echoes the pseudonym it was shown; the tool must receive the real email.
    class Echo:
        def __init__(self): self.n = 0
        def complete(self, *, messages, **kw):
            self.n += 1
            if self.n == 1:
                tok = messages[-1]["content"].split("<email:")[1].split(">")[0]
                return ModelReply(tool_calls=[tc(1, "lookup_order", order_id="1002", email=f"<email:{tok}>")])
            return ModelReply(text="It has shipped.")
    a = make_agent([])
    a.router.providers = {"fast": Echo(), "strong": Echo()}
    r = a.run("Where is order 1002? jane@example.com", JANE)
    assert r.trace[0]["result"]["status"] == "shipped" and r.answer == "It has shipped."
    assert "jane@example.com" not in str(r.trace)       # trace is pseudonymised too


def test_idempotent_refund_replay(make_agent):
    a = make_agent([ModelReply(tool_calls=[tc(1, "issue_refund", order_id="1001", email="jane@example.com", amount=89.0, reason="broken"),
                                           tc(2, "issue_refund", order_id="1001", email="jane@example.com", amount=89.0, reason="broken")]),
                    ModelReply(text="Refunded $89.00.")])
    r = a.run("refund 1001", JANE)
    assert r.refunded == 89.0 and r.trace[1]["result"].get("idempotent_replay")
    assert len(a.audit.events("money.moved")) == 1


def test_turn_and_tool_budgets_escalate(make_agent):
    forever = [ModelReply(tool_calls=[tc(i, "lookup_order", order_id="1002", email="jane@example.com"),
                                      tc(i + 100, "check_refund_eligibility", order_id="1002", email="jane@example.com")]) for i in range(30)]
    r = make_agent(forever).run("hi", JANE)
    assert r.escalated and r.handoff and "tool calls" in r.guardrail_events[0]


def test_turn_limit_escalates(make_agent):
    forever = [ModelReply(tool_calls=[tc(i, "lookup_order", order_id="1002", email="jane@example.com")]) for i in range(30)]
    r = make_agent(forever).run("hi", JANE)
    assert r.escalated and r.turns == 8 and "turn limit" in r.handoff.summary


def test_cost_budget_escalates(make_agent):
    big = ModelReply(tool_calls=[tc(1, "lookup_order", order_id="1002", email="jane@example.com")], input_tokens=200_000, output_tokens=10)
    r = make_agent([big, ModelReply(text="never")]).run("refund please", JANE)   # strong tier, priced
    assert r.escalated and any("cost" in g for g in r.guardrail_events)


def test_supervisor_approval_end_to_end(make_agent):
    a = make_agent([ModelReply(tool_calls=[tc(1, "issue_refund", order_id="1006", email="sam@example.com", amount=320.0, reason="damaged")]),
                    ModelReply(text="A supervisor is reviewing your refund.")])
    r = a.run("damaged desk converter, refund order 1006", SAM)
    assert r.pending_approval and r.refunded == 0 and r.escalated and a.policy_engine.queue.pending()
    a.approve(r.pending_approval, SUP)
    a.router.providers["strong"].script = [ModelReply(tool_calls=[tc(2, "issue_refund", order_id="1006", email="sam@example.com", amount=320.0, reason="damaged", approval_id=r.pending_approval)]),
                                           ModelReply(text="Refunded $320.00.")]
    r2 = a.run("any update on my refund?", SAM, conversation_id=r.conversation_id)
    assert r2.refunded == 320.0 and r2.decisions[-1]["rule"] == "refund.approved_by_supervisor"
    assert a.audit.verify()[0] and a.memory.history(r.conversation_id, SAM.subject)[0]["role"] == "user"


def test_memory_erasure(make_agent):
    a = make_agent([ModelReply(text="hello")])
    r = a.run("hi jane@example.com", JANE)
    assert "[EMAIL REDACTED]" in a.memory.history(r.conversation_id, JANE.subject)[0]["content"] or "<email:" in a.memory.history(r.conversation_id, JANE.subject)[0]["content"]
    assert a.memory.erase(JANE.subject) == 2 and a.memory.history(r.conversation_id, JANE.subject) == []


def test_trace_export_is_redacted(make_agent, tmp_path):
    from support_agent.telemetry import Tracer, summarise
    a = make_agent([ModelReply(text="hi")], tracer=Tracer(tmp_path / "t.jsonl"))
    a.run("hi jane@example.com", JANE)
    text = (tmp_path / "t.jsonl").read_text()
    assert "jane@example.com" not in text and '"name": "conversation"' in text
    assert summarise(a.tracer)["conversations"] == 1
