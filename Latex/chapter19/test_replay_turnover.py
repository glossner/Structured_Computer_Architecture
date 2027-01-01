"""Recheck the cycle budget independently from the peak schedule."""
from decimal import Decimal as D
import unittest
import replay_tables as rt
from replay_turnover import account


class TurnTests(unittest.TestCase):
    def setUp(self):
        self.probes = rt.rows(rt.BASE / "retirement/controls.csv")
        self.records = rt.rows(rt.BASE / "retirement/suite.csv")
        self.points = rt.unique(rt.rows(rt.DATA / "mapping.csv"), "processor")

    def test_time_reversal(self):
        runs = account(self.records, self.points)
        self.assertEqual(len(runs), 129)
        app = [r for r in runs if r["core"] == "sustained" and r["build"] == "o1"]
        self.assertEqual(len(app), 22)
        wins = [r["saving_us"] for r in app if r["saving_us"] > 0]
        self.assertEqual(len(wins), 6)
        self.assertEqual(round(sum(wins)/1000, 3), D("0.484"))
        self.assertEqual(round(min(r["saving_us"] for r in app)/1000, 3), D("-2.227"))
        tie = sum(r["drain_us"] for r in app)*10**6 / sum(r["cycles"] for r in app)
        self.assertEqual(round(tie, 2), D("669.49"))
        self.assertEqual(round(D(self.points["sustained"]["r2r_ps"]) - tie, 2), D("18.89"))
        self.assertEqual(round((D(self.points["sustained"]["r2r_ps"])/tie - 1)*100, 2), D("2.82"))

    def test_directed_times(self):
        periods = {k: D(p["r2r_ps"]) for k, p in self.points.items()}
        ns = {(r["core"], r["count"]): int(r["cycles"]) * periods[r["core"]] / 1000 for r in self.probes}
        self.assertEqual(len(ns), 9)
        self.assertEqual([round(ns[k, "32768"]/1000, 3) for k in ("drain", "sustained")],
                         [D("10.779"), D("5.651")])
        self.assertEqual([round(ns[k, "64"], 2) for k in ("drain", "sustained")],
                         [D("175.51"), D("183.11")])

    def test_reject_wrong_group_and_changed_operand_stream(self):
        for field, reason in (("trace", "retirement stream"), ("group2", "groups"), ("issued", "counters")):
            trial = [dict(r) for r in self.records]
            next(r for r in trial if r["core"] == "stream" and r["build"] == "o3")[field] = "0"
            with self.assertRaisesRegex(ValueError, reason):
                account(trial, self.points)
