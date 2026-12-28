"""Check the short-run cohort and the worked simultaneous-completion example."""
from pathlib import Path
import unittest
import recheck_short as replay


class ShortReplay(unittest.TestCase):
    def setUp(self):
        self.rows = replay.collect.read(Path(__file__).resolve().parent /
                                        "scalar_zmmul/short.csv")

    def test_matching_cohorts(self):
        self.assertEqual(len(self.rows), 87)
        self.assertEqual(len({r["image"] for r in self.rows}), 4)
        self.assertEqual(len({r["core"] for r in self.rows}), 25)
        self.assertEqual(len({(r["core"], r["build"]) for r in self.rows}), 29)
        self.assertEqual(replay.verify(self.rows), replay.EXPECTED)

    def test_missing_control(self):
        with self.assertRaises(ValueError):
            replay.verify(self.rows[1:])

    def test_individual_finish_instant_matters(self):
        row, = [r for r in self.rows if r["core"] == "solo4" and r["variant"] == "hard"]
        times = list(map(int, row["hart_cycles"].split()))
        self.assertEqual(times, list(range(1_158_600, 1_158_604)))
        self.assertEqual(max(times), int(row["cycles"]))
        self.assertEqual(int(row["retired"]), 4 * 357_505)
        self.assertEqual(round(int(row["retired"]) / max(times), 4), 1.2343)
        row["hart_cycles"] = " ".join(map(str, reversed(times)))
        with self.assertRaises(ValueError):
            replay.verify(self.rows)
