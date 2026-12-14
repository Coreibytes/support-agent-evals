from datetime import date

import pytest

from support_agent.agent import Agent
from support_agent.inference.provider import ScriptedProvider
from support_agent.inference.router import Router
from support_agent.tools import Store
from support_agent.types import Principal

TODAY = date(2026, 12, 14)
JANE = Principal("c-jane", "customer", "jane@example.com")
SAM = Principal("c-sam", "customer", "sam@example.com")
T1 = Principal("e-101", "agent_t1", "t1@northlight.example")
SUP = Principal("e-7", "supervisor", "sup@northlight.example")
AUD = Principal("e-9", "auditor", "audit@northlight.example")


@pytest.fixture
def make_agent():
    def _mk(script, **kw):
        p = ScriptedProvider(script)
        return Agent(Store(TODAY), Router({"fast": p, "strong": p}, sleep=lambda s: None), **kw)
    return _mk
