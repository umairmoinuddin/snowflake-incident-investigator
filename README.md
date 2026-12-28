# Snowflake incident investigator with Claude Agent SDK

**Two reports are nearly an hour out of date. Do you page the same team for both?**

## Situation — Two alerts at 10 a.m.

In this synthetic incident replay, the orders report last refreshed at 9:05 a.m. UTC. Billing last refreshed at 9:06. Both missed the 15-minute freshness target by a wide margin.

Imagine you’re on call. You could send both alerts to the upstream team. Then you check the delivery timestamps. **The orders data arrived at 9:57. The latest billing delivery was at 9:08.** That changes the first question you should ask about each report.

![At 10 a.m., the orders source is 3 minutes old and the report is 55 minutes old against a 15-minute freshness target.](preview.png)

## Task — Decide who should investigate first

I wanted the on-call engineer to get a specific next step, see the measurements behind it and know when the evidence was too weak to pick an owner. I also wanted to keep database access and remediation under the operator’s control.

## Action — Give the agent two checks and verify its recommendation

I built a [read-only SQL query](incidents.sql) that captures both timestamps and compares the row count with the number of distinct event IDs. The operator selects one incident. The [Claude Agent SDK adapter](agent.py) exposes two MCP tools for that incident.

- **Freshness** compares the age of the source delivery with the age of the report.
- **Quality** checks for extra rows that could make a refresh worth investigating even when the timestamps look healthy.

The agent can propose a route. The [Python host](investigator.py) checks that both tools ran, applies its own decision rules and supplies the final action. If the proposal disagrees with the rules or a tool check is missing, the host requests human review. The agent has no SQL console and cannot page a team or restart a job.

## Result — One minute apart, two different investigations

| Incident | Before · Report age alone | After · Evidence and first action |
| --- | --- | --- |
| Orders | 55 minutes old | The source is 3 minutes old with no extra rows. **Check the reporting task history** with the pipeline owner. |
| Billing | 54 minutes old | The source is 52 minutes old with no extra rows. **Ask the upstream owner to verify delivery.** |
| Mixed | 80 minutes old | The source is 60 minutes old and there are 10 extra rows. **Request human review** before choosing an owner. |

For orders, the useful question became **“When did the reporting task last run, and did it pick up the 9:57 delivery?”** The replay identifies where to look first. Finding the cause still requires the task history.

I ran [24 offline checks](evaluation.py) across six synthetic incidents. All 12 complete, matching paths verified. The host also held back all six conflicting recommendations and all six attempts with an incomplete tool history. These results test the routing safeguards. Live model accuracy and time saved on call remain unmeasured.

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
