"""Retrieval over the policy documents in knowledge/.

A small BM25 index with paragraph-level chunks and stable citation ids. The agent cites
chunk ids when it states policy, and the eval checks that cited chunks exist and that
policy answers are grounded. Swap the retriever for a vector store at scale; keep the
citation contract.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

from .config import ROOT

_TOKEN = re.compile(r"[a-z0-9]+")
# Question words alone should never make an unrelated policy look relevant.
# Use the same vocabulary for the query and index. Keep numbers and negation.
_STOP = frozenset(
    "a an the and are as at be by can could did do does for from have how i in is it may me my of on or our should "
    "that this to was we what when where which who will with would you your".split()
)
_ALIASES = {
    "refunds": "refund", "refunded": "refund", "returns": "return",
    "orders": "order", "items": "item", "packages": "package", "transcripts": "transcript",
    "broken": "damaged", "picture": "photo", "pictures": "photo", "manager": "supervisor",
}


@dataclass
class Chunk:
    id: str
    doc: str
    heading: str
    text: str


def _tokens(s: str) -> list[str]:
    return [_ALIASES.get(t, t) for t in _TOKEN.findall(s.lower()) if t not in _STOP]


class KnowledgeBase:
    def __init__(self, folder: Path | None = None):
        self.chunks: list[Chunk] = []
        for path in sorted((folder or ROOT / "knowledge").glob("*.md")):
            heading, buf, n = path.stem, [], 0
            for line in path.read_text().splitlines() + [""]:
                if line.startswith("#"):
                    if buf:
                        self._add(path.stem, heading, buf, n); n += 1; buf = []
                    heading = line.lstrip("# ").strip()
                elif line.strip() == "":
                    if buf:
                        self._add(path.stem, heading, buf, n); n += 1; buf = []
                else:
                    buf.append(line)
        self._df: dict[str, int] = {}
        self._tf: list[dict[str, int]] = []
        for c in self.chunks:
            tf: dict[str, int] = {}
            for t in _tokens(c.heading + " " + c.text):
                tf[t] = tf.get(t, 0) + 1
            self._tf.append(tf)
            for t in tf:
                self._df[t] = self._df.get(t, 0) + 1
        self._avg = sum(sum(tf.values()) for tf in self._tf) / max(1, len(self._tf))

    def _add(self, doc, heading, buf, n):
        self.chunks.append(Chunk(f"{doc}#{n}", doc, heading, " ".join(buf).strip()))

    def search(self, query: str, k: int = 3) -> list[tuple[Chunk, float]]:
        q, N = dict.fromkeys(_tokens(query)), len(self.chunks)
        scored = []
        for c, tf in zip(self.chunks, self._tf):
            dl, s = sum(tf.values()), 0.0
            for t in q:
                if t not in tf:
                    continue
                idf = math.log(1 + (N - self._df[t] + 0.5) / (self._df[t] + 0.5))
                s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * dl / self._avg))
            if s > 0:
                scored.append((c, s))
        return sorted(scored, key=lambda x: -x[1])[:k]

    def get(self, chunk_id: str) -> Chunk | None:
        return next((c for c in self.chunks if c.id == chunk_id), None)
