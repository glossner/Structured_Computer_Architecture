"""Test the six direct GU100 runs without needing the application sources."""
from pathlib import Path
import unittest
from unittest.mock import patch

if __package__:
    from . import check_crest as crest
else:
    import check_crest as crest


class CrestReplay(unittest.TestCase):
    def test_timer_and_outer_trace(self):
        runs = crest.check()
        for key, clocks in (("gzu", [26899101, 10587212, 7487096]),
                            ("gzu-validation", [26967117, 10612297, 7524401])):
            group = [runs[cpu, key] for cpu in ("paired", "crest4", "crest8")]
            self.assertEqual([int(r["clocks"]) for r in group], clocks)
            self.assertEqual(len({r["image"] for r in group}), 1)
            for row in group:
                self.assertLess(int(row["timed"]), int(row["retired"]))
                self.assertLess(int(row["clocks"]), int(row["cycles"]))

    def test_same_timer_with_changed_slots(self):
        runs = crest.check()
        slots = crest.index(crest.CREST / "slots.csv")

        def corrupt(path, cpu, key):
            direct, budget = runs[cpu, key], slots.get((cpu, key))
            if budget:
                budget = dict(budget, empty=str(int(budget["empty"]) + 1),
                              operands=str(int(budget["operands"]) - 1))
            return direct, budget

        with patch.dict(crest.READ, direct=corrupt):
            with self.assertRaisesRegex(ValueError, "Changed fields"):
                crest.check(Path("."))

    def test_wrong_revision_under_same_preset(self):
        original = crest.index

        def substitute(path):
            table = original(path)
            if path.name == "crest_runs.csv":
                table["paired", "gzu"]["revision"] = "07894bda39d853242c6631df0bb0b8dafb39e030"
            return table

        with patch.object(crest, "index", substitute):
            with self.assertRaisesRegex(ValueError, "Unmatched source"):
                crest.check()
