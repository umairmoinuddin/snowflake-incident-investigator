import unittest

from human_review import compare, queue


class Review(unittest.TestCase):
    def test_judge_bias(self):
        items = queue()
        self.assertEqual(len(items), 6)
        self.assertEqual(sum(a for _, _, a, _ in items), 1)
        self.assertFalse(any(j for _, _, _, j in items))
        # Simulated labels only, never written as human evidence.
        result = compare({k: "pass" if a else "fail" for k, _, a, _ in items})
        self.assertEqual(result["needs_adjudication"], ["billing"])

    def test_unresolved(self):
        self.assertEqual(compare({k: "unsure" for k, *_ in queue()})["labeled"], 0)

    def test_stale(self):
        with self.assertRaises(ValueError):
            compare({"stale": "pass"})
