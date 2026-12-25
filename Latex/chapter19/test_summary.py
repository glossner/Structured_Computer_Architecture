"""Focused regression tests for summary.py (run beside summary.py)."""
import csv
from copy import deepcopy
from decimal import Decimal as D
import json
from pathlib import Path
import unittest

import summary

SUMMARY_DIR = Path(__file__).resolve().parent
PROFILES = list(csv.DictReader((SUMMARY_DIR / "processors.csv").read_text().splitlines()))
RECORDS = json.loads((SUMMARY_DIR / "records.json").read_text())


class SummaryTests(unittest.TestCase):
    def compute(self, records=None):
        return summary.compute(PROFILES, deepcopy(records or RECORDS))

    def test_rv32i_table_ends_chapter(self):
        latex = SUMMARY_DIR.parent
        book = (latex / "00_main.tex").read_text()
        before_next = book.split(r"\include{04_20_", 1)[0].rstrip()
        self.assertTrue(before_next.endswith(r"\include{04_19_4_superscalar}"))
        last = (latex / "04_19_4_superscalar.tex").read_text().rstrip()
        self.assertTrue(last.endswith(r"\input{04_19_5_cumulative}"))
        chapter_end = (latex / "04_19_5_cumulative.tex").read_text().rstrip()
        final_table = chapter_end.rsplit(r"\begin{table}", 1)[1]
        self.assertIn(r"\RiscvSuiteRows", final_table)
        self.assertTrue(final_table.endswith(r"\end{table}"))

    def test_reference_normalizes_to_one(self):
        cases, totals = self.compute()
        reference_cases = [c for c in cases if c["processor"] == "issue1"]
        self.assertTrue(reference_cases)
        self.assertTrue(all(D(c["normalized_time"]) == 1 for c in reference_cases))
        reference_total = next(r for r in totals if r["processor"] == "issue1")
        self.assertEqual(D(reference_total["normalized_total"]), 1)

    def test_period_conversion_is_exact_ps_to_us(self):
        cases, _ = self.compute()
        case = next(c for c in cases if c["processor"] == "pipe" and c["workload"] == "coremark")
        design = RECORDS["designs"]["pipe"]
        period_ps = D(1000) - D(str(design["slack_ps"]))
        expected = D(design["cycles"]["coremark"]) * period_ps / D(1_000_000)
        self.assertEqual(D(case["time_us"]), expected.quantize(D("0.0000000001")))

    def test_total_speedup_is_sum_based_not_geometric_average(self):
        _, totals = self.compute()
        row = next(r for r in totals if r["processor"] == "fe")
        self.assertNotEqual(D(row["total_speedup"]), D(row["geomean_speedup"]))

    def test_missing_case_is_rejected(self):
        records = deepcopy(RECORDS)
        del records["designs"]["pipe"]["cycles"]["coremark"]
        with self.assertRaisesRegex(ValueError, "Missing case for pipe"):
            self.compute(records)

    def test_timeout_is_excluded_from_totals_and_case_times(self):
        cases, totals = self.compute()
        timeout = next(r for r in totals if r["processor"] == "zmul")
        self.assertEqual(timeout["status"], "timeout")
        self.assertEqual(timeout["completed"], 0)
        self.assertEqual(timeout["total_speedup"], "")
        case = next(c for c in cases if c["processor"] == "zmul")
        self.assertEqual(case["status"], "timeout")
        self.assertEqual(case["time_us"], "")
        self.assertEqual(case["normalized_time"], "")

    def test_extra_measured_profile_uses_the_same_reference(self):
        # A copy of the reference tests extension without inventing a clock.
        profiles, records = deepcopy(PROFILES), deepcopy(RECORDS)
        original = next(p for p in profiles if p["id"] == "issue1")
        profiles.append(dict(original, id="copy", label="Repeat"))
        records["designs"]["copy"] = deepcopy(records["designs"]["issue1"])
        cases, totals = summary.compute(profiles, records)
        self.assertEqual(sum(c["processor"] == "copy" for c in cases), 22)
        repeat = next(t for t in totals if t["processor"] == "copy")
        self.assertEqual(repeat["reference"], "issue1")
        self.assertEqual(D(repeat["total_speedup"]), 1)
        self.assertIn("Repeat &", summary.panel(totals, "rv32i"))

    def test_input_substitution_is_rejected(self):
        records = deepcopy(RECORDS)
        records["suites"]["rv32i"]["images"]["coremark"]["sha256"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "Changed inputs"):
            self.compute(records)

    def test_failed_design_cannot_supply_a_projected_count(self):
        records = deepcopy(RECORDS)
        records["designs"]["zmul"]["cycles"]["dsp_bench"] = 999
        with self.assertRaisesRegex(ValueError, "Invalid cycles"):
            self.compute(records)

    def test_zmmul_has_a_separate_reference(self):
        cases, _ = self.compute()
        self.assertEqual({c["reference"] for c in cases if c["suite"] == "zmmul"}, {"zfe"})

    def test_unmeasured_cores_have_no_estimates(self):
        cases, totals = self.compute()
        for row in totals:
            if row["status"] == "unmeasured":
                self.assertFalse(any(c["processor"] == row["processor"] for c in cases))
                for field in ["mapped_MHz", "geomean_ipc", "total_ms", "total_speedup"]:
                    self.assertEqual(row[field], "")


if __name__ == "__main__":
    unittest.main()
