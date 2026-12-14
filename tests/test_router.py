from support_agent.inference.provider import FlakyProvider, ScriptedProvider
from support_agent.inference.router import CircuitBreaker, CostLedger, Router
from support_agent.types import ModelReply, RiskTier


def test_choose_tier():
    r = Router({})
    assert r.choose("where is my order", None).tier == "fast"
    assert r.choose("I want a refund", None).tier == "strong"
    assert r.choose("hello", RiskTier.money).tier == "strong"
    assert r.choose("hello", None, pinned="strong").tier == "strong"


def test_retry_then_success_charges_once():
    p = FlakyProvider(ScriptedProvider([ModelReply(text="ok", input_tokens=1000)]), failures=1)
    r = Router({"fast": p}, sleep=lambda s: None)
    led = CostLedger()
    reply, used = r.complete("fast", system="s", messages=[], tools=[], ledger=led)
    assert reply.text == "ok" and used == "fast" and len(led.calls) == 1 and led.usd > 0


def test_fallback_chain_and_deterministic():
    strong = FlakyProvider(ScriptedProvider([]), failures=9, retryable=False)
    fast = ScriptedProvider([ModelReply(text="from fast")])
    r = Router({"strong": strong, "fast": fast}, sleep=lambda s: None)
    reply, used = r.complete("strong", system="", messages=[], tools=[], ledger=CostLedger())
    assert used == "fast" and reply.text == "from fast"
    r = Router({"strong": strong}, sleep=lambda s: None)
    reply, used = r.complete("strong", system="", messages=[], tools=[], ledger=CostLedger())
    assert used == "deterministic" and reply.stop_reason == "fallback"


def test_circuit_breaker_opens_and_half_opens():
    t = [0.0]
    cb = CircuitBreaker(failures_to_open=2, cooldown_s=10, clock=lambda: t[0])
    cb.record("x", False); assert not cb.is_open("x")
    cb.record("x", False); assert cb.is_open("x")
    t[0] = 11; assert not cb.is_open("x")
