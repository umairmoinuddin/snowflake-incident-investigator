# Reinforcement learning for evidence-based Snowflake incident routing

[![112 of 112 dropped to zero on unseen delays. Original suite 112 / 112, Retrain without Upstream, Delay holdout 0 / 10. Removing upstream delays from training exposed a gap across all three seeds.](story.png)](transfer.json)

[Two model judges](PANEL.md) · [Blind evaluation form](https://umairmoinuddin.github.io/applied-ai-evaluation-platform/review.html). Both models accepted all 50 incorrect proposals. The deterministic rule remains the reference until independent reviewers provide ratings.

**Does 112/112 survive unfamiliar incidents?** No. Removing every upstream delay before training dropped verified routing to **0/10** for that family across three seeds. [See the nine retraining runs](transfer.json) · [Audit 100 model judgments](PANEL.md)

| Family excluded from training | Seed 11 | Seed 29 | Seed 47 |
|---|---:|---:|---:|
| Missing source | 4/14 | 4/14 | 4/14 |
| Late report with duplicates | 10/32 | 10/32 | 17/32 |
| Upstream delay | 0/10 | 0/10 | 0/10 |

Each row retrains the balanced policy independently. The last split removes an entire output class. The other splits keep examples of the review action. Some families overlap, so do not pool counts. The five-flag lookup abstains on every held-out case. The rule passes all by construction because it defines the labels. Retain rule verification and collect new examples before trying to generalize.

Run `python transfer.py > observed.json` with the [training dependencies](https://github.com/umairmoinuddin/applied-ai-evaluation-platform/blob/main/acceleration/requirements.txt). [Training code](research_policy.py) rejects overlapping flag patterns. The original study below tested different timestamps on familiar patterns.

**Which incidents disappear inside a 91% score?** The policy missed all ten upstream failures in a 112-case simulation. Inverse-frequency weighting recovered all ten across three seeds. The verifier also caught six correct answers backed by incomplete evidence.

[Research design and findings](RESEARCH.md) · [Recorded results](research-results.json) · [Experiment code](research_policy.py) · [Research capabilities](CAPABILITIES.md)

## My engineering decisions

- **I designed** a read-only investigation that requires evidence about freshness and duplicates before accepting an incident route.
- **I implemented** [scoped tool reads and decision checks](investigator.py) and a [Claude Agent SDK adapter](agent.py). Missing evidence or disagreement sends the case to review.
- **AI assistance** helped me develop this independent prototype and document its limits. I also [tested two local models as graders](PANEL.md), with no authority to approve routes.
- **What failed** — When I excluded upstream delays from training, the policy missed all ten held-out delays across [three seeds](transfer.json). I kept the deterministic verifier.
- **Before production** I’d have incident responders independently label new cases, then run the router alongside the on-call team and review every missed upstream delay.

## What the 112-case result actually measures

| Evidence | What to inspect |
|---|---|
| Source code | [Investigator](investigator.py) and [policy training](research_policy.py) |
| Reproducible experiment | [Run the comparison](evidence.py) and inspect its [recorded output](evidence.json). |
| Baseline | A lookup table built from 95 training cases matches the balanced policy at 112/112. The unweighted policy gets 102/112 across three seeds. |
| Measured failure | The unweighted model missed every upstream case. All 16 combinations of the five decision flags in the challenge also occurred in training. New timestamps alone do not demonstrate transfer to unseen rules. |
| Architectural decision | Keep the deterministic verifier. Treat reweighting as a test of class imbalance. Before considering deployment, evaluate new fault families and compare against the simple lookup again. |
| Deployment evidence | [Local startup test](test_evidence.py) and [GitHub Actions runs](https://github.com/umairmoinuddin/snowflake-incident-investigator/actions/workflows/tests.yml?query=branch%3Amain). No production deployment is claimed. |

<details>
<summary>Reproduce the result with Python 3.12 and the standard library</summary>

```sh
python evidence.py
python -m unittest -v test_evidence
```

Rebuild the lookup from training labels, score the 112 cases, compare saved model counts and omit one tool on each of six original cases. The lookup assumes both reads and tests classification only.

The test copies only the listed source files and fixtures into a temporary directory, starts a separate Python process with site packages disabled and compares its output with the recorded JSON. The local replay rejects all six incomplete investigations. Neither a live Claude request nor a Snowflake warehouse is required or verified.

</details>

## Tool-calling evaluation

**MCP and connector architecture** determine which observations the investigator can request.

The [MCP server](agent.py) exposes freshness and quality reads. **Deterministic and model-based graders** disagree on billing. The **LLM-as-a-Judge** rejected every proposal, including the verified billing route. [Human-in-the-loop evaluation](human_review.py) lets a reviewer inspect both tool calls and label the proposal before seeing either verdict.

## Snowflake incident investigator with Claude Agent SDK

**At 10 a.m., two stale reports looked like the same problem. Only one had stale source data.**

- **Situation** — In this simulation, the orders report was 55 minutes old and the billing report was 54 minutes old.
- **Task** — Help the on-call engineer decide whom to contact first.
- **Action** — I built a read-only investigator that compares source and report timestamps, checks for duplicate rows and flags conflicting evidence for human review.
- **Result** — The orders data was just 3 minutes old, so the engineer could check the reporting task first. Billing’s source was 52 minutes old, pointing to the upstream team.

![At 10 a.m., the orders source is 3 minutes old and the report is 55 minutes old against a 15-minute freshness target.](preview.png)

## Try it in a minute

Run from the project root with Python 3.11+. The default replay uses standard-library SQLite, the same measurements and the deterministic routing rules. It makes no model or warehouse calls.

    python3 investigator.py orders
    python3 investigator.py mixed
    python3 -m unittest test_investigator

| Case | Source age | Report age | Extra rows | Route |
| --- | ---: | ---: | ---: | --- |
| orders | 3 | 55 | 0 | REPORT |
| billing | 52 | 54 | 0 | SOURCE |
| returns | 6 | 9 | 15 | DUPLICATES |
| stock | 6 | 15 | 0 | HEALTHY |
| unknown | missing | 65 | 0 | REVIEW |
| mixed | 60 | 80 | 10 | REVIEW |

Ages are minutes. Exactly 15 is within the fictional target. A late report plus excess rows is ambiguous. These routes are investigation suggestions. They do not establish root cause.

## Run with Snowflake or Claude

Create a virtual environment, then install the pinned direct dependencies. Keep account configuration outside this checkout.

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m unittest -v

1. **Snowflake only.** Run [incidents.sql](incidents.sql) in Snowsight, or use a named sandbox connection with a small warehouse. Run `python investigator.py --connection sandbox --verify-snowflake` to compare all six rows with SQLite. The query has no table dependencies. No Cortex functions or object creation are needed.
2. **Claude only.** Configure [Claude Agent SDK authentication](https://platform.claude.com/docs/en/agent-sdk/overview) outside Git. Run `python investigator.py orders --claude`. Inspect the evidence and verified flag. A transport failure yields REVIEW with verified false.
3. **Both.** Run `python investigator.py orders --connection sandbox --claude`. The Python host closes the database connection before launching the SDK. The model can request only the selected synthetic metrics through the application tools. Warehouse and Anthropic usage may incur charges.

## Boundaries and evidence

- The session remembers checks for one investigation in memory. A fresh invocation starts empty. There is no cross-user history or automated remediation.
- The adapter requests no built-in tools, ignores local project settings, restricts MCP configuration and requests no session persistence. It sets five turns, a 90-second timeout and a USD 0.25 SDK budget. This is not a billing guarantee. Use a dedicated environment with minimal credentials.
- [Decision tests](test_investigator.py) check the six reference answers, timing boundaries and disagreement. [SDK tests](test_sdk.py) call real decorated tool handlers with scripted model responses and a simulated timeout. CI makes no live Anthropic or Snowflake calls. These tests measure the host contract, not model accuracy.
- Keep inputs synthetic. Connecting to customer telemetry would require identity checks, authorization, data-minimization review and separate evaluation of model behavior.

## Origin

After attending Bruce Hopkins’s [Build Production-Ready Agents Using Claude Agent SDK](https://www.oreilly.com/live-events/build-production-ready-agents-using-claude-agent-sdk/0642572413286/0642572517465/), I adapted the ideas of tool use, observation and scoped memory to reporting incidents. This independent, AI-assisted prototype contains original fixtures and code. No class files, customer data or official Snowflake implementation are included.

## Evaluate the path behind a decision

A correct REVIEW label can hide a failed model call. The evaluator requires a verified decision and inspects the actual tool sequence. Run `python evaluation.py` for 24 offline checks across six cases, including reversed tool order, repeated reads, conflicting recommendations and missing evidence. Results contain tool names, cache hits and timings. The SDK adapter also captures available token, turn, duration and cost counters.

After configuring Claude, `python evaluation.py --live 1` opts into one billable investigation. Increase the number up to six to exercise more cases. A transport failure stops the run. The live gate requires a correct verified route and each tool exactly once. Reported cost per success includes failed attempts, and remains unknown if any cost is unavailable or no attempt succeeded. The offline checks cannot establish live accuracy.

[Compare the five project evaluations and remaining gaps](https://github.com/umairmoinuddin/applied-ai-evaluation-platform).
