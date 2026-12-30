import csv
from copy import deepcopy
from decimal import Decimal as D
import io
import json
import unittest

from replay_tables import BASE, rows, csv_text
import replay_access as ra


class AccessTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source, cls.fixtures = ra.read_reference(BASE, rows)
        cls.stamps = json.loads((BASE / "replay/access_checks.json").read_bytes())
        outputs = ra.render(BASE, rows, csv_text)
        cls.totals = list(csv.DictReader(io.StringIO(outputs["access_totals.csv"])))
        cls.programs = list(csv.DictReader(io.StringIO(outputs["access_programs.csv"])))

    def test_coverage(self):
        self.assertEqual(sum(map(len, self.fixtures.values())), 364)
        self.assertEqual(len(self.totals), 30)
        self.assertEqual(len(self.programs), 675)
        self.assertEqual(sum(t["program"] == "fir" for t in self.programs), 30)
        self.assertEqual(sum(t["program"] == "dsp" for t in self.programs), 15)

    def test_both_ports(self):
        entries = [r for r in self.fixtures["ports/probes"]
                   if r["wait"] == "0" and r["region"] == "striped"]
        for k, clocks, dual in [("pqueue", 128, 0), ("ptwin", 64, 64)]:
            row, = [r for r in entries if r["core"] == k]
            self.assertEqual((row["count"], row["grant_span"], row["dual"]),
                             ("128", str(clocks), str(dual)))
        twin = {int(r["wait"]): r for r in self.fixtures["ports/responses"] if r["core"] == "ptwin"}
        self.assertEqual([int(twin[w]["simultaneous"]) for w in [0, 6, 19]], [131, 0, 0])
        self.assertEqual([int(twin[w]["served2"]) for w in [0, 6, 19]], [137, 34, 12])

    def test_changed_trace(self):
        r = deepcopy(self.source)
        r["ptag"]["o1", "fir"]["trace"] = "x"
        with self.assertRaisesRegex(ValueError, "ptag"):
            ra.audit(r, self.fixtures, self.stamps)

    def test_duplicate_witness(self):
        f = deepcopy(self.fixtures)
        f["ports/trace"][0] = f["ports/trace"][1]
        with self.assertRaisesRegex(ValueError, "probe"):
            ra.audit(self.source, f, self.stamps)

    def test_omitted_control(self):
        stamps = deepcopy(self.stamps)
        del stamps["runs"]["pacedb"]
        with self.assertRaisesRegex(ValueError, "batches"):
            ra.audit(self.source, self.fixtures, stamps)

    def test_aggregation(self):
        maps = {m["key"]: m for m in rows(BASE / "replay/clock_pairs.csv")}
        for r in self.totals:
            key, opt = r["core"], r["build"]
            data = [m for (b, n), m in self.source[key].items() if b == opt and n != "fir"]
            self.assertEqual(len(data), 21)
            self.assertEqual(int(r["cycles"]), sum(int(m["cycles"]) for m in data))
            self.assertEqual(int(r["retired"]), {"o1": 142629652, "o3": 138557601}[opt])
            for p in ("first_r2r", "first_all", "repeat_r2r", "repeat_all"):
                self.assertEqual(D(r[p + "_us"]) * 10**6, D(maps[key][p + "_ps"]) * int(r["cycles"]))

    def test_margin(self):
        a, b = [{r["core"]: r for r in self.totals if r["build"] == build} for build in ("o1", "o3")]
        for batch in (a, b):
            diff = lambda p: (D(batch["ptwin"][p]) - D(batch["pqueue"][p])) / 1000
            self.assertLess(diff("first_r2r_us"), 0)
            self.assertGreater(diff("repeat_r2r_us"), 0)
        self.assertEqual(int(a["pqueue"]["cycles"]) - int(a["ptwin"]["cycles"]), 3680745)
