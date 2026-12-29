"""Test the six direct GU100 runs without needing the application sources."""
from pathlib import Path
import unittest
from unittest.mock import patch

if __package__:
    from . import check_crest as crest
else:
    import check_crest as crest


class CrestReplay(unittest.TestCase):
    def test_single_and_dual_observation_boundaries(self):
        ticket = crest.json.loads((crest.HERE / "crest_verification.json").read_bytes())
        single, left, right = crest.evidence(ticket)
        self.assertEqual(int(single["clocks"]), 13708668)
        self.assertEqual(int(right["last"]) - int(left["first"]) + 1, 14756952)
        self.assertEqual(int(right["first"]) - int(left["first"]), 104)
        self.assertEqual(int(left["timed"]) + int(right["timed"]), 68718676)
        self.assertEqual(int(left["mixed"]), 14291148)
        self.assertLess(int(left["mixed"]), int(left["cycles"]))

    def test_changed_coverage(self):
        for f, value in (("count", 1272), ("waits", [0]), ("signatures", "0" * 64)):
            ticket = crest.json.loads((crest.HERE / "crest_verification.json").read_bytes())
            ticket["checks"]["crest8"]["act"][f] = value
            with self.assertRaisesRegex(ValueError, "act evidence"):
                crest.evidence(ticket)

    def test_swapped_twin_image(self):
        ticket = crest.json.loads((crest.HERE / "crest_verification.json").read_bytes())
        ticket["twin"]["2"]["both.elf"] = ticket["twin"]["1"]["both.elf"]
        with self.assertRaisesRegex(ValueError, "Relocated application"):
            crest.evidence(ticket)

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
