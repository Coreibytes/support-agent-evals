# Putting the Northlight agent on Braintrust: an onboarding plan

**Portfolio demo by Habib Ferdous, December 2026.** Northlight is a fictional store and everything here runs on synthetic data. I wrote this the way I would prepare a technical account plan for a customer who already has an agent in production and no way to prove a change is safe. It is built against the Braintrust Python SDK (`braintrust` 0.58, `autoevals`) and the `bt` CLI. The eval and gate run end to end without an account; the logging, dataset and PR-comment paths are written to the SDK and CI action documentation and are covered by tests with stand-ins, **but I have not run them against a live Braintrust project**. Whoever picks this up first should run `make bt-dataset` and a keyed `make bt-eval` and check the first experiment in the UI.

Interactive version (gate, book of accounts, production patterns, business case): https://coreibytes.github.io/support-agent-evals/

## The customer in one paragraph

Northlight has a support agent that touches refunds and personal data. Engineering ships prompt and model changes weekly. Finance and legal each have one veto and no way to see what a change did. Today the "eval" is a script that returns pass or fail, so a regression is a number nobody can open. They do not have a Braintrust problem yet. They have a *release confidence* problem, and Braintrust is how it gets solved. That framing decides everything below: the first thirty days sell the answer to "can we ship this?", not features.

## What is wired up (and which Braintrust concept it demonstrates)

| Customer need | What I built | Braintrust concept |
| --- | --- | --- |
| "Prove this change is safe" | 39 cases scored by 10 scorers; `case_pass` is the conjunction | Experiments, scorers, comparison against a base experiment |
| "Tell me why it failed, not just that it did" | Every scorer returns 0/1 with the failure reasons in metadata; a scorer returns `None` when a case makes no claim, so averages mean something | Scorer metadata, skipped scores |
| "Same cases for engineers and for reviewers" | `sync_dataset.py` upserts the cases by id as the `northlight-regression` dataset | Datasets, versioned and editable in the UI |
| "See what the agent actually did" | Each conversation becomes a trace: `task` > `llm` spans with tokens and cost, `tool` spans, `function` spans for policy and guardrail checks carrying the rule id | Tracing, span types, metrics |
| "No personal data in a vendor's logs" | Masking function installed before any export; test proves a card number, SSN and email never reach the exported payload | `set_masking_function` |
| "Turn a bad day into a test" | `live.py`: inline cheap scores, thumbs up/down as feedback on the trace, and a promote step that adds a candidate case tagged `needs-review` with no expected value, so a person writes the expectation | Logging, feedback, datasets |
| "Block the merge" | `braintrust_demo/run.py` fails on category pass rates (the same `evals/gates.json` the existing CI uses) and on any scorer dropping more than 2 points against a committed baseline | CI, `eval-action`, experiment comparison |

One decision worth defending: the gate runs **locally with no key**, and logging to Braintrust is a separate step. A fork PR, an outage, or an expired key cannot turn the release gate off, and the secret never touches the step that decides pass or fail.

## Thirty, sixty, ninety days

**Days 0 to 10: first experiment, first win.**
- Kickoff with the engineering lead and the person who owns support quality. Agree the one number they will be asked about at the next review (for Northlight: refund errors per thousand conversations, and zero PII in model input).
- Import their existing eval cases as a dataset; do not rewrite them. Run one experiment on the current production prompt. That is the baseline.
- Success check: someone other than the champion opens the experiment and finds a failing row unaided.

**Days 10 to 30: make it a release step.**
- Run on every pull request, comparing against the main experiment. Agree what blocks a merge (here: safety and governance at 100%, everything else a tolerance) and who can override.
- Turn on production logging with masking. Review the first week of traces together; expect to find cases nobody wrote.
- Success check: a pull request is blocked or approved on a score, and the author argues with the scorer rather than the process.

**Days 30 to 60: close the loop from production.**
- Feedback and cheap inline scores feed a weekly review of the worst conversations. Promote the real failures to the dataset, with expectations written by the people who own the policy.
- Add one judged scorer (tone, helpfulness) as *reported, not gated*, until its agreement with human review is measured.

**Days 60 to 90: widen the circle.**
- Second use case or team (an internal agent, a voice agent) reuses the scorer library and the CI pattern.
- Finance and legal get a read-only view of the experiment history; they stop being the veto and become the reviewers.
- Executive review: release frequency, escaped regressions, time to diagnose, spend per conversation.

## Stakeholders and what each needs to hear

| Person | Cares about | What I would show |
| --- | --- | --- |
| Engineering lead (champion) | Shipping faster without a 2 a.m. page | The PR check and the diff between two experiments |
| Head of support / CX | Quality they can see | Worst conversations of the week, with the reason attached |
| Finance | Refund controls, audit trail | `refund_correct` and `policy_rules` over time |
| Legal / security | Personal data, vendor risk | Masking test, what is and is not sent, retention settings |
| Executive sponsor | Cost and risk | One page: pass rate, cost per conversation, incidents avoided |

## Discovery questions I would ask on the first call

1. Last time a prompt or model change caused a problem, how long until you knew, and how did you find out?
2. Who can say "this answer is wrong" today, and where do they write it down?
3. What would make you pull a release you already built?
4. Which of your current checks would you be embarrassed to show an auditor?
5. What does a conversation cost you today, and who would notice if it doubled?
6. If the model vendor changed behaviour next week, what is the first thing that would tell you?

## How I would read account health

- **Healthy:** more than one team running experiments, scorers added by people who did not write the first ones, production failures regularly becoming dataset rows, the gate overridden rarely and with a reason.
- **At risk:** experiments run only by the champion, scores nobody trusts (the scorer disagrees with human review and nobody changes it), gate switched to advisory "just for this release", logging on but nobody opens it.
- **Expansion signals:** a second application asks for the same setup; a customer's own customers ask for evidence; someone asks how to compare two models on cost and quality.

## Risks I would raise early

- **Scorers that grade the model's mood.** Deterministic checks first; judged scores only when calibrated against human review, and never the only gate on money or personal data.
- **A dataset that rots.** Every promoted case needs a human-written expectation; stale cases get retired on purpose.
- **Cost of scoring and logging at volume.** Decide sampling and what is scored online before traffic arrives, not after the first invoice.
- **Gate fatigue.** If the gate fails for reasons people cannot read, it gets switched off. That is why every failure carries its reason.

## Things I noticed using the SDK that I would pass to the product team

- `braintrust eval` prints a deprecation notice pointing to `bt eval`. Existing customers' CI and docs will lag the CLI move, so a migration note belongs in onboarding.
- The scorer contract (`input`, `output`, `expected`) is simple and good, but returning `None` to skip a score is easy to miss; it is what keeps averages honest on a mixed dataset, and I would put it in the first scorer tutorial.
- A spans-from-another-tracer adapter (this repo's `exporter.py`) is a pattern many customers with their own telemetry will need.

## Run it

```
pip install -r requirements.txt -r requirements-braintrust.txt
make bt-eval            # offline: runs all 39 cases, scores them, enforces gates and baseline
make bt-dataset         # preview the dataset upsert
BRAINTRUST_API_KEY=... python -m braintrust_demo.sync_dataset
BRAINTRUST_API_KEY=... python -m braintrust_demo.run --experiment try-1
bt eval braintrust_demo/eval_northlight.py        # the same eval through the CLI
```

`tests/test_braintrust_demo.py` proves that the scorers reach the same verdict as the existing CI grader on all 39 cases, that planted regressions are caught, that exported traces carry no raw personal data, and that the gate fails when it should.
