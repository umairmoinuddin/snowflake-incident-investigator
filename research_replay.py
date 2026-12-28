"""Replay exported failure targets against the original deterministic investigator."""

import json
import sys

from investigator import replay, snapshot


def verify(rows):
    fixtures = snapshot()
    cases = [fixtures[k] for k in sorted(fixtures)]
    for row in rows:
        i = row["case"]
        if type(i) != int or not 0 <= i < len(cases):
            raise ValueError("Unknown fixture")
        result = replay(cases[i])
        if (
            not result["verified"]
            or result["route"] != row["expected"]
            or sorted(result["evidence"]) != row["required"]
        ):
            raise ValueError("Regression failed")
    return len(rows)


if __name__ == "__main__":
    print(verify(json.load(sys.stdin)))
