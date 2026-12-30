from copy import deepcopy
import csv
from decimal import Decimal as D
import io
import json
import unittest

import replay_compiler as rc
from replay_tables import BASE, rows, csv_text


class CompilerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = json.loads((BASE / "replay/compiler.json").read_bytes())
        cls.observations = rows(BASE / "ilp/observations.csv")
        text = rc.render(BASE, rows, csv_text)
        cls.summary = list(csv.DictReader(io.StringIO(text["compiler_totals.csv"])))
        cls.detail = list(csv.DictReader(io.StringIO(text["compiler_programs.csv"])))

    def test_census(self):
        self.assertEqual(len(self.detail), 21 * 3 * 2)
        self.assertEqual(len(self.summary), 12)
        self.assertFalse(any(x["scope"] == "rv32i_bench" for x in self.detail))
        for row in self.summary:
            if row["scope"] == "source21":
                detail = [r for r in self.detail if r["build"] == row["build"]
                          and r["core"] == row["core"]]
                self.assertEqual(len(detail), 21)
                for f in ("retired", "cycles", "first_r2r_us", "repeat_r2r_us", "repeat_all_us"):
                    self.assertEqual(sum(D(r[f]) for r in detail), D(row[f]))

    def test_o3_to_u(self):
        _, old, new = [r for r in self.summary if r["core"] == "drain"]
        self.assertEqual(int(old["cycles"]) - int(new["cycles"]), 13764251)
        self.assertEqual(D(old["repeat_r2r_ps"]), D("657.3441"))
        delta = (D(old["repeat_r2r_us"]) - D(new["repeat_r2r_us"])) / 1000
        self.assertEqual(round(delta, 3), D("9.048"))
        self.assertGreater(D(old["ipc"]), D(new["ipc"]))

    def test_short(self):
        for core, winner in [("tag", "o3"), ("mulflow", "runtime")]:
            cases = [r for r in self.summary if r["core"] == core]
            for k in ("first_r2r_us", "repeat_r2r_us"):
                self.assertEqual(min(cases, key=lambda r: D(r[k]))["build"], winner)

    def test_bad_cycle_or_trace(self):
        for field in ("issue1", "drain", "image", "trace"):
            data = deepcopy(self.receipt)
            data["points"][0][field] = "0"
            with self.assertRaises(ValueError):
                rc.match(data, self.observations)

    def test_bad_crc(self):
        cases = rows(BASE / "ilp/coremark.csv")
        cases[-1]["crcstate"] = "0000"
        with self.assertRaises(ValueError):
            rc.short(self.receipt, cases)
