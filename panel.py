"""Generate blinded local review packets and score two independent assessments."""

import json
import random
import sys
from itertools import product
from pathlib import Path

from investigator import ACTIONS, classify
from research_prompt import MODEL, RULES, infer, request


def cases():
    rng = random.Random(210)
    pool = list(product(range(0, 45, 3), range(2, 61, 2), [0, 1]))
    rows = []
    for route in ACTIONS:
        for i, m in enumerate(
            rng.sample([x for x in pool if classify(x) == route], 20)
        ):
            proposal = route if i < 10 else rng.choice(sorted(set(ACTIONS) - {route}))
            rows.append(
                {
                    "source_minutes": m[0],
                    "report_minutes": m[1],
                    "extra_rows": m[2],
                    "proposal": proposal,
                }
            )
    rng.shuffle(rows)
    return {f"C{i:03}": r for i, r in enumerate(rows, 1)}


def truth(r):
    return (
        "pass"
        if classify((r["source_minutes"], r["report_minutes"], r["extra_rows"]))
        == r["proposal"]
        else "fail"
    )


def judge():
    digest = next(
        m["digest"] for m in request("/api/tags")["models"] if m["name"] == MODEL
    )
    return {
        "model": MODEL,
        "digest": digest,
        "labels": {
            k: infer(
                RULES
                + " Grade the proposed route. Pass only if correct. "
                + json.dumps(r),
                ["pass", "fail"],
            )
            for k, r in cases().items()
        },
    }


def compare(a, b):
    if (
        set(a) != set(cases())
        or set(b) != set(a)
        or not {*a.values(), *b.values()} <= {"pass", "fail", "unsure"}
    ):
        raise ValueError("Complete both packets with pass, fail or unsure")
    agree = sum(a[k] == b[k] for k in a) / len(a)
    chance = (
        sum(
            list(a.values()).count(c) * list(b.values()).count(c)
            for c in set(a.values())
        )
        / len(a) ** 2
    )
    return {
        "agreement": agree,
        "kappa": (agree - chance) / (1 - chance) if chance < 1 else None,
        "false_pass": sum(a[k] == "fail" and b[k] == "pass" for k in a),
        "false_reject": sum(a[k] == "pass" and b[k] == "fail" for k in a),
        "unresolved": [k for k in a if a[k] != b[k] or "unsure" in (a[k], b[k])],
    }


def read_packet(path):
    packet = json.loads(Path(path).read_text())
    if packet["cases"] != cases() or packet["rubric"] != RULES:
        raise ValueError("Packet changed")
    return packet["labels"]


if __name__ == "__main__":
    if sys.argv[1:] == ["judge"]:
        data = judge()
    elif len(sys.argv) == 3:
        if Path(sys.argv[1]).samefile(sys.argv[2]):
            raise ValueError("Two separate reviewers required")
        a, b = map(read_packet, sys.argv[1:])
        j = json.loads(Path("panel-judge.json").read_text())["labels"]
        data = {
            "humans": compare(a, b),
            "first_vs_model": compare(a, j),
            "second_vs_model": compare(b, j),
        }
    elif len(sys.argv) == 1:
        data = {"rubric": RULES, "cases": cases(), "labels": {k: "" for k in cases()}}
    else:
        raise SystemExit("panel.py [judge | first.json second.json]")
    print(json.dumps(data, indent=2))
