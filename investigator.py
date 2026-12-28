"""A read-only investigation with bounded evidence and verified routing."""

import argparse
import asyncio
import json
import time
import sqlite3
from pathlib import Path

SQL = Path(__file__).with_name("incidents.sql").read_text()
CASES = ("orders", "billing", "returns", "stock", "unknown", "mixed")
ACTIONS = {
    "REPORT": "Check the reporting task history with the pipeline owner.",
    "SOURCE": "Ask the upstream owner to verify the latest delivery.",
    "DUPLICATES": "Review repeated event IDs before refreshing the report.",
    "REVIEW": "Hold the diagnosis and request a human review.",
    "HEALTHY": "Continue monitoring. No intervention proposed.",
}


def snapshot(connection=None):
    if connection:
        import snowflake.connector

        with snowflake.connector.connect(
            connection_name=connection,
            session_parameters={
                "STATEMENT_TIMEOUT_IN_SECONDS": 30,
                "QUERY_TAG": "synthetic_incident_lab",
            },
        ) as db:
            with db.cursor() as cursor:
                rows = cursor.execute(SQL).fetchall()
    else:
        db = sqlite3.connect(":memory:")
        try:
            db.execute("PRAGMA query_only = ON")
            rows = db.execute(SQL).fetchall()
        finally:
            db.close()
    if sorted(r[0] for r in rows) != sorted(CASES):
        raise ValueError("Unexpected case keys")
    return {name: (source, report, extra) for name, source, report, extra in rows}


def classify(metrics):
    source, report, extra = metrics
    if any(type(v) is not int or v < 0 for v in metrics) or source > report:
        return "REVIEW"
    if extra:
        return "REVIEW" if report > 15 else "DUPLICATES"
    if source > 15:
        return "SOURCE"
    return "REPORT" if report > 15 else "HEALTHY"


class Investigation:
    """One case per invocation. A repeated read returns the same snapshot."""

    def __init__(self, metrics):
        self.metrics = metrics
        self.evidence = {}
        self.calls = []
        self.usage = {}

    def read(self, tool):
        start = time.perf_counter_ns()
        hit = tool in self.evidence
        if hit:
            result = self.evidence[tool]
        elif tool == "freshness":
            result = dict(
                source_minutes=self.metrics[0], report_minutes=self.metrics[1]
            )
        elif tool == "quality":
            result = dict(extra_rows=self.metrics[2])
        else:
            raise ValueError("Unsupported evidence request")
        answer = self.evidence.setdefault(tool, result.copy()).copy()
        self.calls.append(
            dict(
                tool=tool,
                cache_hit=hit,
                elapsed_us=round((time.perf_counter_ns() - start) / 1000, 3),
            )
        )
        return answer

    def conclude(self, proposal):
        supported = set(self.evidence) == {
            "freshness",
            "quality",
        } and proposal == classify(self.metrics)
        route = proposal if supported else "REVIEW"
        return dict(
            route=route,
            verified=supported,
            action=ACTIONS[route],
            evidence={k: v.copy() for k, v in self.evidence.items()},
            trajectory=list(self.calls),
            usage=self.usage.copy(),
        )


def replay(metrics):
    case = Investigation(metrics)
    case.read("freshness")
    case.read("quality")
    return case.conclude(classify(metrics))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("incident", choices=CASES, nargs="?", default="orders")
    p.add_argument("--connection", help="Optional named sandbox connection")
    p.add_argument(
        "--claude", action="store_true", help="Call Anthropic. Usage charges may apply."
    )
    p.add_argument("--verify-snowflake", action="store_true")
    args = p.parse_args()
    if args.verify_snowflake and (not args.connection or args.claude):
        p.error("Parity requires --connection without --claude")
    data = snapshot(args.connection)
    if args.verify_snowflake:
        if data != snapshot():
            raise SystemExit("Snapshot mismatch")
        print("All six synthetic cases match SQLite.")
        return
    metrics = data[args.incident]
    if args.claude:
        from agent import investigate

        report = asyncio.run(investigate(Investigation(metrics)))
    else:
        report = replay(metrics)
    print(
        json.dumps(
            dict(
                incident=args.incident,
                mode="claude" if args.claude else "replay",
                **report,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
