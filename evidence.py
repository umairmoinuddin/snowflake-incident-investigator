"""Reproduce the synthetic comparison with the Python standard library."""

import json
from pathlib import Path


def compare():

    from itertools import product

    from investigator import Investigation, classify, snapshot

    # Match the neural policy's synthetic grids and five boolean input features.
    excluded = set(snapshot().values())
    train = [
        x
        for x in product(
            (None, 0, 3, 10, 15, 16, 25, 50), (5, 10, 15, 16, 30, 55), (0, 1)
        )
        if x not in excluded
    ]
    test = [
        x
        for x in product(
            (None, 1, 7, 14, 17, 23, 59, 90), (2, 9, 14, 17, 29, 60, 100), (0, 3)
        )
        if x not in excluded
    ]

    def key(row):
        source, report, extra = row
        return (
            (source or 0) > 15,
            report > 15,
            (source or 0) > report,
            source is None,
            extra > 0,
        )

    lookup = {}
    for row in train:
        if lookup.setdefault(key(row), classify(row)) != classify(row):
            raise ValueError("Conflicting training labels")
    result = {
        "training_cases": len(train),
        "challenge_cases": len(test),
        "seen_flag_patterns": len(lookup),
        "unseen_flag_patterns": len({key(r) for r in test} - lookup.keys()),
        "lookup_correct": sum(lookup.get(key(r)) == classify(r) for r in test),
    }
    for trial in json.loads(Path("research-results.json").read_text())["trials"]:
        counts = trial["challenge"]
        if sum(v["n"] for v in counts.values()) != len(test):
            raise ValueError("Challenge size changed")
        result.setdefault(
            "recorded_balanced" if trial["balanced"] else "recorded_uniform", []
        ).append(sum(v["correct"] for v in counts.values()))
    rejected = 0
    for row in snapshot().values():
        case = Investigation(row)
        case.read("freshness")
        rejected += not case.conclude(classify(row))["verified"]
    result["correct_answers_rejected_for_missing_quality"] = rejected
    return result


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2, sort_keys=True, allow_nan=False))
