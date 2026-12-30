from copy import deepcopy
import csv
from decimal import Decimal as D
import io
import json
import unittest

import replay_gu as gu
from replay_tables import BASE, rows, csv_text


class GUTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trials = gu.cases(BASE, rows)
        cls.stamps = json.loads((BASE / "replay/gu_checks.json").read_bytes())
        exports = gu.render(BASE, rows, csv_text)
        cls.times = {r["core"] + "/" + r["seed"]: r
                     for r in csv.DictReader(io.StringIO(exports["gu_intervals.csv"]))}
        cls.panel = exports["gu_rows.tex"]

    def test_gu_inputs(self):
        self.assertEqual(len(self.times), 103)
        self.assertEqual({r["crcfinal"] for r in self.times.values()}, {"988c", "844d"})
        self.assertEqual(self.panel.count(r"\\"), 12)
        for key, r in self.times.items():
            n = int(r["retired"])
            self.assertLess(n, int(r["whole_retired"]))
            self.assertLess(int(r["cycles"]), int(r["whole_cycles"]))
            self.assertEqual(r["ipc"], f"{D(n)/int(r['cycles']):.9f}", key)

    def test_missing_case(self):
        stamps = deepcopy(self.stamps)
        del stamps["span64/gzu-validation"]
        with self.assertRaisesRegex(ValueError, "missing or extra"):
            gu.audit(self.trials, stamps)

    def test_timing_envelope(self):
        for field in ["last", "first", "end", "begin", "retire4", "grants", "idle0", "noPending"]:
            r = dict(self.trials["span64/gzu"][1])
            r[field] = str(int(r[field]) + 1)
            with self.assertRaises(ValueError, msg=field):
                gu.verify(r)

    def test_swapped_inputs(self):
        stamps = deepcopy(self.stamps)
        stamps["pulse64/gzu"] = stamps["pulse64/gzu-validation"]
        with self.assertRaisesRegex(ValueError, "counters"):
            gu.audit(self.trials, stamps)

    def test_changed_observer(self):
        stamps = deepcopy(self.stamps)
        stamps["quay64/gzu-validation"]["driver"] = "1" * 64
        with self.assertRaisesRegex(ValueError, "observer"):
            gu.audit(self.trials, stamps)

    def test_no_borrowed_period(self):
        clocks = {r["key"]: r for r in rows(BASE / "replay/clock_pairs.csv")}
        for r in self.times.values():
            k = r["core"]
            for period in ("first_r2r", "first_all", "repeat_r2r", "repeat_all"):
                if k in {"knot64", "braid64"}:
                    self.assertEqual(r[period + "_ms"], "")
                else:
                    self.assertEqual(D(r[period + "_ms"]) * 10**9,
                                     D(clocks[k][period + "_ps"]) * int(r["cycles"]))

    def test_plink_first_margin_only_on_performance(self):
        def delta(seed, boundary):
            return self.time("plink", seed, boundary) - self.time("ptag", seed, boundary)
        self.assertLess(delta("gzu", "first"), 0)
        self.assertGreater(delta("gzu-validation", "first"), 0)
        for seed in gu.SEEDS:
            self.assertGreater(delta(seed, "repeat"), 0)

    def time(self, key, seed, boundary):
        return D(self.times[key + "/" + seed][boundary + "_r2r_ms"])

    def test_round_only_at_end(self):
        def span_minus_flight(which):
            return self.time("span64", "gzu", which) - self.time("flight64", "gzu", which)
        self.assertLess(span_minus_flight("first"), 0)
        self.assertEqual(round(span_minus_flight("repeat") * 1000, 3), D("8.679"))
