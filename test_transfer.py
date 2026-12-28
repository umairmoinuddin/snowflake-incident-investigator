import json
import unittest
from pathlib import Path

from panel import cases, compare, truth


class Transfer(unittest.TestCase):
    def test_packets(self):
        self.assertEqual(
            cases(), json.loads(Path("panel-blank.json").read_text())["cases"]
        )
        labels = {k: truth(r) for k, r in cases().items()}
        self.assertEqual(list(labels.values()).count("pass"), 50)
        self.assertEqual(len({tuple(r.values()) for r in cases().values()}), 100)
        self.assertEqual(compare(labels, labels)["kappa"], 1)
        with self.assertRaises(ValueError):
            compare(labels, {})
        score = compare(
            labels, json.loads(Path("panel-judge.json").read_text())["labels"]
        )
        self.assertEqual((score["false_pass"], score["false_reject"]), (50, 7))

    def test_family_holdouts(self):
        study = json.loads(Path("transfer.json").read_text())
        self.assertEqual(len(study), 3)
        for trials in study.values():
            self.assertEqual([t["seed"] for t in trials], [11, 29, 47])
            for t in trials:
                self.assertEqual(t["n"], len(t["rows"]))
                self.assertEqual(t["verified"], sum(r["trace_ok"] for r in t["rows"]))
                self.assertEqual(t["lookup_coverage"], 0)
                self.assertEqual(t["rule_verified"], t["n"])
