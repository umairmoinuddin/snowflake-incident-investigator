"""Blind review of synthetic proposals. Never modifies the reference labels."""

import argparse
import hashlib
import json
from pathlib import Path

from investigator import ACTIONS, Investigation, snapshot
from research_prompt import RULES


def queue():
    fixtures = snapshot()
    prompt = json.loads(Path(__file__).with_name("research-results.json").read_text())[
        "prompt"
    ]
    items = []
    for row in prompt["rows"]:
        case = Investigation(fixtures[row["case"]])
        for name in row["calls"]:
            case.read(name)
        actual = case.conclude(row["proposal"])["verified"]
        if actual != row["verified"]:
            raise ValueError("Stale verifier result")
        view = {
            "case": row["case"],
            "calls": row["calls"],
            "evidence": case.evidence,
            "proposal": row["proposal"],
        }
        key = hashlib.sha256(
            json.dumps([RULES, view], sort_keys=True).encode()
        ).hexdigest()
        items.append((key, view, actual, row["judge"] == "pass"))
    return items


def review(out, ask=input):
    items = queue()
    print(RULES)
    print("A pass requires both evidence reads and the correct route.", ACTIONS)
    labels = {}
    for key, view, _, _ in items:
        print(json.dumps(view, indent=2))
        label = ask("pass / fail / unsure > ").strip().lower()
        if label not in {"pass", "fail", "unsure"}:
            raise ValueError("Invalid label")
        labels[key] = label
    with out.open("x") as f:
        json.dump(labels, f, indent=2)


def compare(labels):
    items = queue()
    if set(labels) != {k for k, *_ in items} or any(
        v not in ("pass", "fail", "unsure") for v in labels.values()
    ):
        raise ValueError("Incomplete or stale review")
    disagreements = []
    resolved = 0
    for key, view, actual, judge in items:
        if labels[key] == "unsure":
            disagreements.append(view["case"])
            continue
        resolved += 1
        if (labels[key] == "pass") != actual or judge != actual:
            disagreements.append(view["case"])
    return {
        "labeled": resolved,
        "needs_adjudication": disagreements,
        "judge_matches_verifier": sum(a == j for _, _, a, j in items),
        "total": len(items),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["label", "compare"])
    args = parser.parse_args()
    dest = Path(__file__).with_name("local-review.json")
    if args.mode == "label":
        review(dest)
    else:
        print(json.dumps(compare(json.loads(dest.read_text())), indent=2))
