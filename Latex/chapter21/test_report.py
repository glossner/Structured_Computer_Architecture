"""Regression checks on the experiment ledger and published examples."""
import copy
import csv
from pathlib import Path
import unittest

import bristol
import report


class Pairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = report.read((report.ROOT / "runs.csv").read_text())
        cls.pairs = {a["name"]: (a, b) for a, b in report.validate(cls.rows)}

    def test_decision_from_launch_costs(self):
        def extra(name, field):
            off, on = self.pairs[name]
            return on[field] - off[field]
        self.assertEqual([extra("ring-8", k) for k in ("cycles", "clocks")], [-4035, -4060])
        self.assertEqual([extra("SSSP-2048", k) for k in ("cycles", "clocks")], [18392, 18392])
        self.assertEqual([extra("SSSP-2048", "cycles") + n * extra("ring-8", "cycles")
                          for n in (4, 5)], [2252, -1783])

    def reject(self, field):
        rows = copy.deepcopy(self.rows)
        row = rows[1]
        row[field] = "c"*64 if type(row[field]) is str else row[field] + 1
        with self.assertRaises(ValueError):
            report.validate(rows)

    def test_digest(self):
        for field in ("elf", "sim", "reference", "events"):
            self.reject(field)

    def test_wrong_interval(self):
        for field in ("work", "first", "last", "stopIndex", "clocks"):
            self.reject(field)

    def test_wrong_counters(self):
        for field in ("issue1", "retire2", "inactive", "hit", "vp", "okV", "wrongV", "discarded"):
            self.reject(field)

    def test_missing_pair(self):
        with self.assertRaises(ValueError):
            report.validate(self.rows[:-1])

    def test_measurement_boundaries(self):
        a, b = self.pairs["ring-8"]
        self.assertEqual((a["work"], b["work"], a["clocks"], b["clocks"]),
                         (26625, 26625, 8377, 4317))
        self.assertEqual((a["cycles"], b["cycles"], a["retire0"], b["retire0"]),
                         (8628, 4593, 419, 444))
        self.assertEqual(b["cycles"] - b["retire0"] - a["cycles"] + a["retire0"], -4060)
        self.assertEqual((a["read"], b["read"]), (8, 8))
        self.assertNotEqual(a["trace"], b["trace"])
        self.assertEqual(a["events"], b["events"])

    def test_abstention(self):
        a, b = self.pairs["ring-256"]
        self.assertEqual((a["clocks"], b["clocks"], b["vp"]), (14019, 14019, 0))
        self.assertEqual(report.predictions(a, b)[-2:], ["---", "0.00"])

    def test_direction_of_change(self):
        a, b = self.pairs["bfs-2048"]
        self.assertEqual(report.predictions(a, b)[-2:], ["97.18", "2.78"])
        self.assertEqual((b["okV"], b["wrongV"], b["discarded"]), (2000, 58, 386))
        self.assertEqual((a["read"], b["read"], b["firstMiss"] - a["firstMiss"]),
                         (2754, 2754, -22))
        self.assertEqual(report.whole(a, b)[-3:], ["540", "354", "186"])

    def test_graph_and_sparse(self):
        a, b = self.pairs["SSSP-256"]
        self.assertEqual((a["clocks"], b["clocks"], b["vp"], b["okV"], b["wrongV"],
                          b["discarded"]), (23313, 25367, 3048, 811, 223, 2014))
        a, b = self.pairs["cg-128"]
        self.assertEqual((a["roiInt"], a["roiFp"], a["load"], a["retire0"], b["vp"]),
                         (5933, 11608, 60754, 73044, 0))
        self.assertEqual(a["clocks"], b["clocks"])

    def test_two_denominators(self):
        a, b = self.pairs["SSSP-2048"]
        self.assertEqual((a["first"], b["first"], a["clocks"], a["cycles"]),
                         (324525, 324525, 190916, 528156))
        self.assertEqual((b["wrongV"], b["read"], a["read"], b["firstMiss"] - a["firstMiss"]),
                         (1902, 4266, 4266, -44))
        self.assertEqual(report.whole(a, b)[-3:], ["18,392", "10,664", "7,728"])
        self.assertEqual(report.performance(a, b)[-1], "9.63")
        self.assertEqual(report.percent(b["cycles"] - a["cycles"], a["cycles"]), "3.48")

    def test_same_source_views(self):
        for name, expected in report.tables(self.rows).items():
            self.assertEqual((report.ROOT / name).read_text(), expected)


class Sockets(unittest.TestCase):
    def setUp(self):
        with (Path(__file__).resolve().parent / "sockets.csv").open() as f:
            self.rows = list(csv.DictReader(f))

    def test_scope(self):
        self.assertEqual(len(self.rows), 42)
        self.assertEqual(bristol.render(self.rows), (bristol.ROOT / "sockets.tex").read_text())

    def test_units(self):
        self.rows[0]["metric"] = "cycles"
        with self.assertRaises(ValueError):
            bristol.render(self.rows)

    def test_platforms(self):
        self.rows[0]["cores"] = "176"
        with self.assertRaises(ValueError):
            bristol.render(self.rows)

    def test_instruction_count(self):
        self.rows[0]["instructions"] = "1"
        with self.assertRaises(ValueError):
            bristol.render(self.rows)

    def test_mini_application(self):
        r = {v["cpu"]: v for v in self.rows if v["app"] == "minibude"}
        self.assertEqual([r[k]["value"] for k in ("vera", "turin-9r45")], ["130.88", "61.48"])
        self.assertAlmostEqual(int(r["vera"]["instructions"]) / int(r["turin-9r45"]["instructions"]),
                               3.59, places=2)
