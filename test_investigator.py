import unittest
from investigator import Investigation, snapshot, replay

EXPECTED = {
    "orders": "REPORT",
    "billing": "SOURCE",
    "returns": "DUPLICATES",
    "stock": "HEALTHY",
    "unknown": "REVIEW",
    "mixed": "REVIEW",
}


class Decisions(unittest.TestCase):
    def test_six_incidents(self):
        self.assertEqual(
            {k: replay(v)["route"] for k, v in snapshot().items()}, EXPECTED
        )

    def test_inclusive_boundary(self):
        self.assertEqual(replay((15, 15, 0))["route"], "HEALTHY")
        self.assertEqual(replay((15, 16, 0))["route"], "REPORT")

    def test_invalid_metrics(self):
        for m in [(0, 0, -1), (None, 10, 1), (20, 9, 0), (True, 5, 0)]:
            self.assertEqual(replay(m)["route"], "REVIEW")

    def test_unsupported_or_missing_evidence(self):
        c = Investigation(snapshot()["orders"])
        c.read("quality")
        self.assertFalse(c.conclude("REPORT")["verified"])
        c.read("freshness")
        for proposal in ["SOURCE", "REPORT then restart", "HEALTHY", None]:
            self.assertEqual(c.conclude(proposal)["route"], "REVIEW")

    def test_scoped_memory(self):
        a, b = Investigation(snapshot()["orders"]), Investigation(snapshot()["billing"])
        a.read("freshness")["source_minutes"] = 999
        self.assertEqual(a.read("freshness")["source_minutes"], 3)
        self.assertFalse(b.evidence)
        with self.assertRaises(ValueError):
            a.read("query_sql")
