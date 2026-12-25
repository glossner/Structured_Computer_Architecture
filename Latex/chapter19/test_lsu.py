"""The port study must keep one binary, timer and timing boundary per comparison."""
import csv
from decimal import Decimal as D
from io import StringIO
import unittest

import lsu_tables as lsu
from summary import csv_text


class PortStudy(unittest.TestCase):
    def setUp(self):
        self.data = lsu.read()

    def table(self, name):
        text = lsu.render(self.data, csv_text)[f"lsu/{name}.csv"]
        return list(csv.DictReader(StringIO(text)))

    def test_elapsed_time_and_cohorts(self):
        all_runs = self.table("times")
        self.assertEqual(len(all_runs), 45 * 8)
        for opt, ticks in zip(lsu.OPTS, (315940715, 312306567)):
            summaries = {r["core"]:r for r in self.table("totals") if r["opt"] == opt}
            reference = summaries["mulflow"]
            self.assertEqual(int(reference["cycles"]), ticks)
            for core, row in summaries.items():
                sample = [r for r in all_runs if r["core"]==core and r["opt"]==opt]
                self.assertEqual(len(sample), 22)
                self.assertEqual(sum(D(r["estimated_ms"]) for r in sample), D(row["estimated_ms"]))
                self.assertEqual(sum(int(r["retired"]) for r in sample), int(reference["retired"]))
                for r in sample:
                    self.assertEqual(D(r["estimated_ms"]), D(r["cycles"])*D(r["ps"])/10**9)
                    self.assertGreaterEqual(D(r["all_ms"]), D(r["estimated_ms"]))

    def test_timer_is_not_suite_coremark(self):
        timer = self.table("timer")
        self.assertEqual(len(timer), 17)
        gu = {r["core"]:r for r in timer if r["key"]=="gzu"}
        self.assertEqual({int(r["retired"]) for r in gu.values()}, {27853338})
        self.assertEqual(int(gu["mulflow"]["cycles"]), 72282530)
        self.assertEqual(int(gu["paced"]["cycles"]), 55016140)
        self.assertGreater(D(gu["swift"]["ipc"]), D(gu["rapid"]["ipc"]))
        self.assertGreater(D(gu["swift"]["estimated_ms"]), D(gu["rapid"]["estimated_ms"]))
        for r in timer:
            self.assertEqual(D(r["estimated_ms"]), D(r["cycles"])*D(r["r2r"])/10**9)

    def test_changed_inputs_or_outputs_fail(self):
        for dataset, keys in dict(hardware=["image","trace","result","retired","group3","ramHit"],
                observed=["image","trace","begin","last","retire3","issue1","idle3","loads"],
                timing=["r2r","overall","electrical"], short=["trace","cycles"],
                fir=["kernel_end","verified_outputs"], relax=["trace","retired"], micro=["instructions"]).items():
            row = self.data[dataset][0]
            for key in keys:
                with self.subTest(dataset=dataset,field=key):
                    old, row[key] = row[key], "-1"
                    with self.assertRaises(ValueError):
                        lsu.check(self.data)
                    row[key] = old

    def test_missing_or_duplicate_records_fail(self):
        for name in ("hardware","micro","observed","short","timing","relax"):
            with self.subTest(table=name):
                rows = self.data[name]
                tail = rows.pop()
                with self.assertRaises(ValueError):
                    lsu.check(self.data)
                rows.append(rows[0])
                with self.assertRaises(ValueError):
                    lsu.check(self.data)
                rows[-1] = tail

    def test_no_legacy_forwarding_on_repaired_cores(self):
        record = next(r for r in self.data["hardware"] if r["core"] in lsu.FINAL)
        record["forwarded"] = "1"
        with self.assertRaisesRegex(ValueError, "Unqualified bypass"):
            lsu.check(self.data)

    def test_histogram_gap_and_bound(self):
        r = next(x for x in self.data["micro"] if x["region"]=="dependent_loads")
        old, r["gaps"] = r["gaps"], "5x126"
        with self.assertRaisesRegex(ValueError, "Missing grant"):
            lsu.check(self.data)
        r["gaps"] = old
        self.data["bound"][0]["alu4_load5"] = "99999999"
        with self.assertRaisesRegex(ValueError, "dependency floor"):
            lsu.check(self.data)
