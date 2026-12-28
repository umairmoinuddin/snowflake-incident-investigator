# Reinforcement learning for evidence-based Snowflake incident routing

**Which incidents disappear inside a 91% score?** The policy missed all ten upstream failures in a 112-case simulation. Inverse-frequency weighting recovered all ten across three seeds. The verifier also caught six correct answers backed by incomplete evidence.

[Research design and findings](RESEARCH.md) · [Recorded results](research-results.json) · [Experiment code](research_policy.py) · [Research capabilities](CAPABILITIES.md)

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
