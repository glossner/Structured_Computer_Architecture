from copy import deepcopy
import csv
from decimal import Decimal as D
import io
import json
import unittest

import replay_products as rp
from replay_tables import BASE, rows, csv_text


class ProductTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = rp.load_cases(BASE, rows)
        cls.receipts = json.loads((BASE / "replay/product_checks.json").read_bytes())
        results = rp.render(BASE, rows, csv_text)
        cls.programs = list(csv.DictReader(io.StringIO(results["product_programs.csv"])))
        cls.batches = list(csv.DictReader(io.StringIO(results["product_batches.csv"])))

    def test_counts(self):
        self.assertEqual(sum(map(len, self.cases.values())), 284)
        self.assertEqual(sum(r["scope"] == "kernel" for r in self.programs), 16)
        self.assertEqual(len(self.programs), 300)
        self.assertEqual(len(self.batches), 12)
        self.assertEqual({r["core"] for r in self.batches}, set(rp.FULL))

    def test_omit_pilot_row(self):
        cases = deepcopy(self.cases)
        cases["mul4a"].popitem()
        with self.assertRaises(ValueError):
            rp.compare(cases, self.receipts)

    def test_changed_count(self):
        cases = deepcopy(self.cases)
        cases["muladd"]["o3/matmult-int"]["cycles"] += 1
        with self.assertRaises(ValueError):
            rp.compare(cases, self.receipts)

    def test_changed_stream(self):
        for key in ("sha256", "trace_sha256", "expected"):
            cases, receipts = deepcopy(self.cases), deepcopy(self.receipts)
            cases["flow64"]["o1/coremark"][key] = "x"
            receipts["flow64"]["digest"] = rp.digest(cases["flow64"])
            with self.assertRaisesRegex(ValueError, "stream"):
                rp.compare(cases, receipts)

    def test_short_filter(self):
        cases, receipts = deepcopy(self.cases), deepcopy(self.receipts)
        cases["mul4b"]["o1/fir"]["verified_outputs"] = 1023
        receipts["mul4b"]["digest"] = rp.digest(cases["mul4b"])
        with self.assertRaisesRegex(ValueError, "FIR bounds"):
            rp.compare(cases, receipts)

    def test_ratios(self):
        periods = {r["key"]: r for r in rows(BASE / "replay/clock_pairs.csv")}
        for r in self.batches:
            key, build = r["core"], r["build"]
            data = self.cases[key]
            sub = [x for x in data.values() if x["opt"] == build and x["name"] != "fir"]
            self.assertEqual(len(sub), 21)
            cycles = sum(t["cycles"] for t in sub)
            retired = {"o1": 142629652, "o3": 138557601}[build]
            self.assertEqual(int(r["cycles"]), cycles)
            self.assertEqual(int(r["retired"]), retired)
            self.assertEqual(r["ipc"], f"{D(retired)/cycles:.9f}")
            for period in ("first_r2r", "first_all", "repeat_r2r", "repeat_all"):
                self.assertEqual(D(r[period + "_us"]) * 10**6, D(periods[key][period + "_ps"]) * cycles)

    def test_which_boundary(self):
        o1 = {r["core"]: r for r in self.batches if r["build"] == "o1"}
        def delta(p):
            return round((D(o1["mul4"][p]) - D(o1["mulflow"][p])) / 1000, 3)
        self.assertEqual(delta("repeat_r2r_us"), D("-4.961"))
        self.assertEqual(delta("repeat_all_us"), D("2.075"))

    def test_model_grid(self):
        for path, n in (("d7audit/model", 38), ("taxonomy/direction", 8), ("taxonomy/joint", 5)):
            samples = [r for r in rows(BASE / (path + ".csv")) if r.get("images", "1") == "1"]
            keys = {(r["program"], r["build"], r["mode"]) for r in samples}
            self.assertEqual(len(samples), len(keys))
            self.assertEqual(len({m for _, _, m in keys}), n)
            self.assertEqual(len({(p, b) for p, b, _ in keys}), 43)
            self.assertEqual(len(keys), n * 43)
