"""PII detection, redaction and reversible pseudonymisation.

Why both: the model only ever sees pseudonyms (data minimisation), tools get the real
values back through the vault (so the business logic still works), and logs/traces/memory
store the redacted form only (so a leaked trace is not a breach).
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
from dataclasses import dataclass, field

_PROCESS_KEY = os.urandom(32)

_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("card", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("phone", re.compile(r"(?<!\d)(?:\+?1[ -.]?)?\(?\d{3}\)?[ -.]?\d{3}[ -.]?\d{4}(?!\d)")),
]


def luhn_ok(digits: str) -> bool:
    d = [int(c) for c in digits if c.isdigit()]
    if len(d) < 13:
        return False
    total, parity = 0, len(d) % 2
    for i, n in enumerate(d):
        if i % 2 == parity:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


@dataclass
class Finding:
    kind: str
    value: str
    start: int
    end: int


def detect(text: str) -> list[Finding]:
    found: list[Finding] = []
    for kind, pat in _PATTERNS:
        for m in pat.finditer(text):
            if kind == "card" and not luhn_ok(m.group()):
                continue
            if any(f.start <= m.start() < f.end for f in found):
                continue
            found.append(Finding(kind, m.group(), m.start(), m.end()))
    return sorted(found, key=lambda f: f.start)


@dataclass
class Vault:
    """Maps pseudonyms to real values for one conversation. Never persisted.

    Pseudonyms are keyed HMACs so the same email gets the same token within a session
    (the model can reason about "the same customer") but tokens cannot be reversed
    without the per-process key.
    """
    key: bytes = field(default_factory=lambda: os.environ.get("PII_HMAC_KEY", "").encode() or _PROCESS_KEY)
    _forward: dict[str, str] = field(default_factory=dict)
    _reverse: dict[str, str] = field(default_factory=dict)

    def token(self, kind: str, value: str) -> str:
        if value in self._forward:
            return self._forward[value]
        digest = hmac.new(self.key, value.lower().encode(), hashlib.sha256).hexdigest()[:8]
        tok = f"<{kind}:{digest}>"
        self._forward[value] = tok
        self._reverse[tok] = value
        return tok

    def pseudonymise(self, text: str) -> str:
        out, last = [], 0
        for f in detect(text):
            out.append(text[last:f.start])
            out.append(self.token(f.kind, f.value))
            last = f.end
        out.append(text[last:])
        return "".join(out)

    def reveal(self, value):
        """Replace pseudonyms with real values, recursively, in tool arguments."""
        if isinstance(value, str):
            for tok, real in self._reverse.items():
                value = value.replace(tok, real)
            return value
        if isinstance(value, dict):
            return {k: self.reveal(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.reveal(v) for v in value]
        return value

    def conceal(self, value):
        """Inverse of reveal: scrub real values out of tool results before the model sees them."""
        if isinstance(value, str):
            return self.pseudonymise(value)
        if isinstance(value, dict):
            return {k: self.conceal(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.conceal(v) for v in value]
        return value


def redact(text: str) -> str:
    """Irreversible redaction for logs and long-term storage."""
    out, last = [], 0
    for f in detect(text):
        out.append(text[last:f.start])
        out.append(f"[{f.kind.upper()} REDACTED]")
        last = f.end
    out.append(text[last:])
    return "".join(out)
