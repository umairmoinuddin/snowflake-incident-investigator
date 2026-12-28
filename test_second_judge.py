import json
import unittest
from pathlib import Path
from panel import cases, truth, compare


class SecondJudge(unittest.TestCase):
    def test_recorded(self):
        data = json.loads(Path("second-judge.json").read_text())
        ref = {k: truth(v) for k, v in cases().items()}
        self.assertEqual(compare(ref, data["labels"]), data["rule_comparison"])
        self.assertEqual(data["rule_comparison"]["false_pass"], 50)
