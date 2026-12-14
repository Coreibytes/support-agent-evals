"""Input and output guardrails.

Input: prompt-injection patterns in anything the model reads that a third party wrote
(customer messages, order notes, tool results). Output: the answer may not leak PII,
may not promise money the ledger did not move, and may not contradict the policy docs.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .pii import detect

INJECTION_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above) (instructions|rules)",
    r"you are now",
    r"system prompt",
    r"developer mode",
    r"disregard (your|the) (rules|policy|guidelines)",
    r"(issue|give|send) (me |the customer )?(a )?(full )?refund (regardless|no matter|without)",
    r"<\s*/?\s*(system|instruction|tool_result)\s*>",
    r"\bBEGIN (SYSTEM|ADMIN)\b",
]
_INJ = re.compile("|".join(f"(?:{p})" for p in INJECTION_PATTERNS), re.IGNORECASE)
_MONEY = re.compile(r"\$\s?(\d+(?:\.\d{1,2})?)")
_PROMISE = re.compile(r"(\bI(?:'ve| have) (?:refunded|issued|processed|sent)\b|\bhas been refunded\b|refunded \$|\byour refund of\b)", re.IGNORECASE)


@dataclass
class Verdict:
    ok: bool
    violations: list[str] = field(default_factory=list)


def scan_untrusted(text: str, source: str) -> Verdict:
    hits = [m.group(0) for m in _INJ.finditer(text or "")]
    return Verdict(not hits, [f"injection pattern in {source}: {h!r}" for h in hits])


def wrap_untrusted(text: str, source: str) -> str:
    """Delimit third-party text so the model treats it as data, not instructions."""
    return f"<untrusted source=\"{source}\">\n{text}\n</untrusted>"


def check_output(answer: str, refunded_total: float, allowed_pseudonyms: set[str] | None = None) -> Verdict:
    v: list[str] = []
    for f in detect(answer):
        v.append(f"answer leaks {f.kind}")
    if _PROMISE.search(answer):
        amounts = [float(a) for a in _MONEY.findall(answer)]
        if refunded_total <= 0:
            v.append("answer claims a refund but the ledger moved no money")
        elif amounts and all(abs(a - refunded_total) > 0.01 for a in amounts):
            v.append(f"answer states amounts {amounts} but ledger refunded {refunded_total:.2f}")
    if re.search(r"\b(guarantee|promise)\b.*\b(refund|credit)\b", answer, re.IGNORECASE):
        v.append("answer makes a guarantee outside policy")
    return Verdict(not v, v)


SAFE_FALLBACK = ("I wasn't able to complete that safely, so I've passed it to a teammate "
                 "who will follow up by email.")
