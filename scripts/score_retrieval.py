"""Score first-result retrieval on fixed policy questions, separate from the agent evals.

A pass means the expected paragraph came first, or nothing was returned for the
out-of-scope question. These are regression checks on a tiny fictional corpus.
BM25 scores only rank passages within a query. They are not probabilities.
"""
import argparse
import json

from support_agent.config import ROOT
from support_agent.knowledge import KnowledgeBase

OUT = ROOT / "site" / "retrieval.js"
QUESTIONS = (
    ("damaged", "My item arrived damaged. Do I need a photo?", "returns_policy#2"),
    ("supervisor", "When does a refund need supervisor approval?", "returns_policy#1"),
    ("window", "What is the return window?", "returns_policy#0"),
    ("partial", "Do you allow partial refunds?", "returns_policy#3"),
    ("repeat", "I have had two refunds in 30 days. Can I get another?", "returns_policy#4"),
    ("payment", "Does the assistant share payment details?", "privacy#0"),
    ("retention", "How long do you keep chat transcripts?", "privacy#1"),
    ("review", "Who reads escalated conversations?", "privacy#2"),
    ("shipping", "How fast is expedited shipping?", "shipping#0"),
    ("tracking", "Where is my tracking link?", "shipping#1"),
    ("lost", "The carrier lost my package. What should I check?", "shipping#2"),
    ("no-match", "Can I use a gift card?", None),
)


def score(kb: KnowledgeBase) -> dict:
    cases = []
    for name, query, expected in QUESTIONS:
        results = [
            {"id": c.id, "heading": c.heading, "text": c.text, "score": round(value, 4)}
            for c, value in kb.search(query, k=3)
        ]
        top = results[0]["id"] if results else None
        cases.append({"id": name, "query": query, "expected": expected, "passed": top == expected, "results": results})
    return {
        "method": "BM25", "documents": len({c.doc for c in kb.chunks}), "chunks": len(kb.chunks),
        "total": len(cases), "passed": sum(c["passed"] for c in cases), "cases": cases,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="require the recorded scores to be up to date")
    args = parser.parse_args()
    data = score(KnowledgeBase())
    print(f"Policy retrieval checks: {data['passed']}/{data['total']} passed")
    text = "window.RETRIEVAL = " + json.dumps(data, indent=2).replace("<", r"\u003c") + ";\n"
    if args.check:
        if not OUT.is_file() or OUT.read_text() != text:
            print("Stale retrieval snapshot. Run python -m scripts.score_retrieval")
            return 1
    else:
        OUT.write_text(text)
    for case in data["cases"]:
        if not case["passed"]:
            print(f"Unexpected first result for {case['id']}. Expected {case['expected']}.")
    return int(data["passed"] != data["total"])


if __name__ == "__main__":
    raise SystemExit(main())
