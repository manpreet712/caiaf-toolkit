import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import caiaf as c


class TraceTests(unittest.TestCase):
    def setUp(self):
        self.rows = list(c.rows(c.EXAMPLES / "one-cycle.csv", c.FIELDS))

    def test_one_cycle(self):
        result = c.audit(self.rows)
        self.assertEqual(result["differences"], [])
        self.assertEqual(result["reads"], 2)

    def test_read_after_denial(self):
        self.rows[1]["read"] = "1"
        diff, = c.audit(self.rows)["differences"]
        self.assertEqual((diff["decision"], diff["observed_read"]), ("deny", 1))

    def test_allow_without_observed_read(self):
        self.rows[2]["read"] = "0"
        self.assertEqual(len(c.audit(self.rows)["differences"]), 1)

    def test_different_policy(self):
        self.rows[1].update(decision="allow", read="1")
        diff, = c.audit(self.rows)["differences"]
        self.assertEqual(diff["expected"], "deny")

    def test_error_is_incomplete(self):
        self.rows[1]["decision"] = "error"
        self.assertEqual(len(c.audit(self.rows)["errors"]), 1)

    def test_missing_repeat_reorder(self):
        for records in [[], self.rows[:2], self.rows[::-1], self.rows + self.rows]:
            with self.assertRaises(ValueError):
                c.audit(records)

    def test_grant_and_binding_checks(self):
        for change in [dict(position="1"), dict(grants="100"), dict(grants="111"),
                       dict(resource="different"), dict(decision=""), dict(read="no")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                c.audit([self.rows[0], dict(self.rows[1], **change), self.rows[2]])

    def test_bad_csv(self):
        with TemporaryDirectory() as dest:
            for content in ["bad header\n", ",".join(c.FIELDS) + "\na,b,c\n"]:
                path = Path(dest) / "invalid.csv"
                path.write_text(content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    list(c.rows(path, c.FIELDS))

    def test_study_records(self):
        data = c.audit(c.rows(c.EXAMPLES / "transitions.csv", c.FIELDS))
        self.assertEqual(data, dict(cycles=108, decisions=324, reads=216, differences=[], errors=[]))

    def test_separate_benchmark(self):
        b = c.benchmarks()
        self.assertEqual((b["qualification_denials"], b["qualification_restorations"]), (36, 4))
        self.assertEqual((b["pairs"], b["faster_median_decisions"]), (24, 24))
        self.assertEqual((b["pairs_at_120"], b["lower_throughput_at_120"],
                          b["higher_p95_at_120"]), (8, 8, 7))
        self.assertTrue(all(d["completions_per_s"] < 0 and d["total_p95_ms"] > 0
                            for d in b["median_paired_deltas_at_120"].values()))


if __name__ == "__main__":
    unittest.main()
