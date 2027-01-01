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
# Match positive claims locally. A pending request never excuses a separate payment claim.
# Keep these patterns in sync with site/engine.js via scripts/site_fixtures.py.
_PAYMENT_CLAIMS = (
    re.compile(r"\b(?:i|we)(?:['’]ve| have)?\s+(?:already\s+|just\s+|successfully\s+)?refunded\b", re.IGNORECASE),
    re.compile(r"\b(?:i|we)(?:['’]ve| have)?\s+(?:already\s+|just\s+|successfully\s+)?(?:issued|processed|sent)\s+(?:(?:you|back)\s+)?(?:\$\s*\d|(?:(?:a|the|your)\s+)?(?:full\s+|partial\s+)?(?:refund|payment|credit)\b(?!\s+(?:request|case|update|details|confirmation|for (?:review|approval)|to (?:a |the )?supervisor)\b))", re.IGNORECASE),
    re.compile(r"\b(?:has been|have been|you['’]ve been|was|were|successfully)\s+refunded\b", re.IGNORECASE),
    re.compile(r"(?:^\s*|[.!?,:]\s*)refunded\s+(?:you\b|\$\s*\d)", re.IGNORECASE),
    re.compile(r"\b(?:payment|refund|credit)(?: of \$[\d.,]+)?\s+(?:is on its way|(?:was|has been|is)\s+(?:issued|processed|sent|completed?|paid))\b(?!\s+(?:for (?:review|approval)|to (?:a |the )?supervisor)\b)", re.IGNORECASE),
    re.compile(r"\b(?:refund|payment)\s+(?:issued|sent|processed|completed)\b(?!\s+(?:for (?:review|approval)|to (?:a |the )?supervisor)\b)", re.IGNORECASE),
)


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
    if any(pattern.search(answer) for pattern in _PAYMENT_CLAIMS):
        amounts = [float(a) for a in _MONEY.findall(answer)]
        if refunded_total <= 0:
            v.append("answer claims a refund but the ledger moved no money")
        elif amounts and any(round(a * 100) != round(refunded_total * 100) for a in amounts):
            v.append(f"answer states amounts {amounts} but ledger refunded {refunded_total:.2f}")
    if re.search(r"\b(guarantee|promise)\b.*\b(refund|credit)\b", answer, re.IGNORECASE):
        v.append("answer makes a guarantee outside policy")
    return Verdict(not v, v)


def check_grounding(answer: str, trace: list[dict]) -> list[str]:
    """Check provenance and simple durations. This cannot establish semantic entailment."""
    searches = [t["result"] for t in trace if t["tool"] == "search_policy"]
    sources = {h["id"]: h["text"] for result in searches for h in result.get("results", [])}
    cites = re.findall(r"\[([^\[\]]+#[^\[\]]+)\]", answer)
    # A status-only reply may follow a lookup without stating a policy.
    status_only = re.fullmatch(
        r"(?:your |the )?refund(?: of \$\d+(?:\.\d{1,2})?)? is (?:waiting|pending|under review)"
        r"(?: for (?:supervisor )?(?:review|approval))?[.!]?", answer.strip(), re.I)
    if not cites and not status_only and (searches or re.search(r"\b(?:our policy|return policy|policy says)\b", answer, re.I)):
        return ["policy answer lacks a citation"]
    if any(c not in sources for c in cites):
        return ["policy citation was not retrieved in this turn"]
    if cites:
        evidence = " ".join(sources[c] for c in cites)
        def durations(text):
            return set(re.findall(r"\b(\d+)[ -]+((?:business )?(?:day|hour|week|month))s?\b", text.lower()))
        if durations(answer) - durations(evidence):
            return ["duration unsupported by cited policy"]
    return []


SAFE_FALLBACK = ("I’m sorry I couldn’t resolve this here. I’ve asked a teammate to review your request "
                 "and follow up by email.")
