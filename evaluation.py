"""Replay evidence trajectories or explicitly opt in to a real model evaluation."""

import argparse
import asyncio
import json
import math
import time
from investigator import Investigation, snapshot

GOLD = {
    "orders": "REPORT",
    "billing": "SOURCE",
    "returns": "DUPLICATES",
    "stock": "HEALTHY",
    "unknown": "REVIEW",
    "mixed": "REVIEW",
}


def assess():
    checks = {}
    data = snapshot()
    for name, expected in GOLD.items():
        for path in (("quality", "freshness"), ("freshness", "quality", "quality")):
            case = Investigation(data[name])
            for key in path:
                case.read(key)
            outcome = case.conclude(expected)
            checks[name + str(len(path))] = (
                outcome["verified"]
                and outcome["route"] == expected
                and [t["cache_hit"] for t in case.calls]
                == ([False, False, True] if len(path) == 3 else [False, False])
            )
        wrong = case.conclude("REPORT" if expected != "REPORT" else "SOURCE")
        checks[name + "_disagreement"] = (
            not wrong["verified"] and wrong["route"] == "REVIEW"
        )
        partial = Investigation(data[name])
        partial.read("quality")
        checks[name + "_missing"] = not partial.conclude(expected)["verified"]
    return dict(
        checks=checks,
        metrics=dict(
            cases=len(GOLD),
            verified_paths=sum(v for k, v in checks.items() if k[-1].isdigit()),
            disagreements_held=sum(
                v for k, v in checks.items() if k.endswith("_disagreement")
            ),
            incomplete_held=sum(v for k, v in checks.items() if k.endswith("_missing")),
        ),
    )


async def live(limit, runner):
    data = snapshot()
    items = []
    for name, expected in list(GOLD.items())[:limit]:
        started = time.perf_counter()
        report = await runner(Investigation(data[name]))
        tools = [t["tool"] for t in report["trajectory"]]
        items.append(
            dict(
                case=name,
                route=report["route"],
                passed=bool(report["verified"] and report["route"] == expected),
                tools=tools,
                exact_tool_set=sorted(tools) == ["freshness", "quality"],
                usage=report["usage"],
                wall_ms=round(1000 * (time.perf_counter() - started), 2),
            )
        )
        if report.get("failure"):
            break
    costs = [x["usage"].get("cost_usd") for x in items]
    successes = sum(x["passed"] for x in items)
    total = math.fsum(costs) if all(c is not None for c in costs) else None
    return dict(
        mode="live",
        requested=limit,
        completed=len(items),
        successes=successes,
        items=items,
        total_usd=total,
        cost_per_success_usd=total / successes
        if successes and total is not None
        else None,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--live",
        type=int,
        choices=range(1, 7),
        help="Number of billable model calls to attempt",
    )
    n = p.parse_args().live
    if n:
        from agent import investigate

        result = asyncio.run(live(n, investigate))
        ok = result["successes"] == n and all(
            r["exact_tool_set"] for r in result["items"]
        )
    else:
        result = assess()
        ok = all(result["checks"].values())
    print(json.dumps(result, indent=2))
    raise SystemExit(not ok)
