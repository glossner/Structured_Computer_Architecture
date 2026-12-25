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

    def check_new_tables(self, module, fields):
        data = module.read()
        for name, contents in module.render(RECORDS, data).items():
            self.assertEqual(contents, (SUMMARY_DIR / name).read_text())
        for key, field in fields:
            row = data[key][0]
            self.assertIn(field, row)
            broken = {**data, key: [{**row, field: "-1"}]+data[key][1:]}
            with self.subTest(table=key, field=field), self.assertRaises(ValueError):
                module.render(RECORDS, broken)

    def test_predicted_blocks(self):
        self.check_new_tables(summary.blocks_tables, (
            ("cadence", "cycles"), ("timing", "r2r"), ("stages", "period_ps"),
            ("sizing", "hit32"), ("fir", "outputs"), ("suite", "trace"),
            ("suite", "grant3"), ("suite", "noReady"), ("suite", "group0"),
            ("pilot", "cycles"), ("suite", "multiTaken"), ("flow", "retired")))
        data = summary.blocks_tables.read()
        row = next(x for x in data["suite"] if x["core"] == "scout")
        row["rereads"] = str(int(row["previews"]) + 1)
        with self.assertRaises(ValueError):
            summary.blocks_tables.render(RECORDS, data)

    def test_physical_names(self):
        self.check_new_tables(summary.names_tables, (
            ("cadence", "cycles"), ("trace", "free"), ("trace", "allocated"),
            ("guards", "prf_with_row_space"), ("guards", "prf_and_rob"),
            ("suite", "waw"), ("suite", "trace"), ("suite", "group4"),
            ("timing", "r2r"), ("stages", "period_ps")))

    def test_d7_calibration_and_accounting(self):
        self.check_new_tables(summary.audit_tables, (
            ("traces","trace_sha256"), ("conservation","issue_load_RAW"),
            ("conservation","supply_retired"), ("conservation","commit_recovery"),
            ("model","cycles"), ("model","parity_period_ps"), ("overlap","interaction_cycles"),
            ("rank","rank_1"), ("attribution","saved_cycles"), ("bounds","latFour_cycles"),
            ("fir","cycles"), ("stages","setup_ps"), ("suite","repairs")))

    def test_bottleneck_budget_and_direction(self):
        tables = summary.taxonomy_tables
        data = tables.read()
        for name, contents in tables.render(RECORDS, data).items():
            self.assertEqual(contents, (SUMMARY_DIR / name).read_text())
        for file, key, core in (("targets/slots", "front0", "sustained"),
                                ("targets/slots", "blockedBank", "sustained"),
                                ("targets/slots", "idle4", "sustained"),
                                ("targets/slots", "rows", "sustained"),
                                ("repair/suite", "trace", "prefix"),
                                ("throughput/suite", "cycles", "tag"),
                                ("taxonomy/direction", "jalr_misses", "xor64"),
                                ("taxonomy/direction", "bxx_misses", "perfectB"),
                                ("taxonomy/direction", "cycles", "stock"),
                                ("taxonomy/joint", "redirects", "FCBSU"),
                                ("taxonomy/joint", "retired", "CBS"),
                                ("d7audit/model", "retired", "FCBSUW")):
            broken = {**data, file: deepcopy(data[file])}
            row = next(r for r in broken[file] if r.get("core", r.get("mode")) == core)
            row[key] = "1" if key == "bxx_misses" else "-1"
            with self.subTest(file=file, key=key), self.assertRaises(ValueError):
                tables.render(RECORDS, broken)
        for key in ("taxonomy/direction", "d7audit/model"):
            with self.subTest(missing=key), self.assertRaises(ValueError):
                tables.render(RECORDS, {**data, key: data[key][1:]})

    def test_observed_issue_and_commit(self):
        self.check_new_tables(summary.throughput_tables, (
            ("cadence", "grant0"), ("cadence", "commit1"), ("cadence", "ack"),
            ("edges", "grants"), ("loss", "cycles0"), ("harts", "commit0"), ("shared", "trace"),
            ("stages", "period_ps"), ("timing", "overall"),
            ("suite", "result"), ("suite", "cycles"), ("suite", "trace")))

    def test_product_cohorts_and_timing(self):
        self.check_new_tables(summary.product_tables, (
            ("timing","r2r"), ("stages","setup_ps"), ("flow/stages","comb_ps"),
            ("shared","sha256"), ("local","cycles"), ("flow/pair","retired"),
            ("flow/time","reg_us"), ("flow/time","retire0"), ("flow/pairs","trace"),
            ("flow/cadence","width4"), ("flow/filter","memory_acks"),
            ("flow/totals","operations"), ("pilots","cycles"), ("micro","grant0")))

    def test_product_window(self):
        self.check_new_tables(summary.product_tables, (
            ("flow/flow64","cycles"), ("flow/pair64","trace_sha256"),
            ("window/profiles","rob_block"), ("window/profiles","bank_gap_slots"),
            ("flow/flow64","issued"),
            ("window/select","period_ps"), ("window/select","launch"),
            ("window/histograms","clocks"), ("window/histograms","bin")))

    def test_target_evidence(self):
        data = summary.target_tables.read()
        outputs = summary.target_tables.render(RECORDS, data)
        for name, contents in outputs.items():
            self.assertEqual(contents, (SUMMARY_DIR / name).read_text())
        for table, key in (("suite", "trace"), ("suite", "rasWrong"), ("timing", "r2r"),
                           ("stages", "comb_ps"), ("baseline", "conditional"), ("depth", "returns"),
                           ("sweep", "hits"), ("sites", "targets"), ("slots", "bank_slots"),
                           ("window", "resolved0"), ("steering", "saved"), ("redirect", "resumed")):
            broken = {**data, table: data[table][:-1]+[{**data[table][-1], key: "-1"}]}
            with self.subTest(table=table), self.assertRaises(ValueError):
                summary.target_tables.render(RECORDS, broken)

    def test_retirement_evidence(self):
        data = summary.retirement_tables.read()
        outputs = summary.retirement_tables.render(RECORDS, data)
        for name, contents in outputs.items():
            self.assertEqual(contents, (SUMMARY_DIR / name).read_text())
        for table, key in (("suite", "trace"), ("controls", "trace_sha256"), ("timing", "r2r"),
                           ("observer", "promises"), ("stages", "comb_ps"), ("timeline", "cycle"),
                           ("memory", "store"), ("reference", "image_sha256")):
            broken = deepcopy(data)
            broken[table][-1][key] = "-1"
            with self.subTest(table=table), self.assertRaises(ValueError):
                summary.retirement_tables.render(RECORDS, broken)

    def test_indexed_evidence(self):
        data = summary.indexed_tables.read()
        self.assertEqual(summary.indexed_tables.render(RECORDS, data), (SUMMARY_DIR / "indexed.tex").read_text())
        for table, key in (("suite", "trace"), ("controls", "indexedLoads"), ("census", "dynamic"),
                           ("timing", "r2r"), ("stages", "comb_ps")):
            broken = deepcopy(data)
            broken[table][-1][key] = "-1"
            with self.subTest(table=table), self.assertRaises(ValueError):
                summary.indexed_tables.render(RECORDS, broken)

    def test_call_evidence(self):
        data = summary.call_tables.read()
        self.assertEqual(summary.call_tables.render(RECORDS, data), (SUMMARY_DIR / "calls.tex").read_text())
        for table, key in (("suite", "trace"), ("controls", "fusedCalls"), ("census", "jalr"),
                           ("timing", "r2r"), ("stages", "comb_ps")):
            broken = deepcopy(data)
            broken[table][-1][key] = "-1"
            with self.subTest(table=table), self.assertRaises(ValueError):
                summary.call_tables.render(RECORDS, broken)

    def test_smt_evidence(self):
        data = summary.smt_tables.read()
        self.assertEqual(summary.smt_tables.render(RECORDS, data), (SUMMARY_DIR / "smt.tex").read_text())
        for table, key in (("harts", "trace"), ("energy", "nJ_per_job"), ("work", "cycles"),
                           ("stages", "comb_ps"), ("batches", "jain")):
            broken = deepcopy(data)
            broken[table][-1][key] = "0"
            with self.subTest(table=table), self.assertRaises(ValueError):
                summary.smt_tables.render(RECORDS, broken)

    def test_rv32i_table_ends_chapter(self):
        latex = SUMMARY_DIR.parent
        book = (latex / "00_main.tex").read_text()
        before_next, chapter, _ = book.partition(r"\include{04_20a_SummitNyte}")
        self.assertTrue(chapter, "Missing SummitNyte chapter after Chapter 19")
        before_next = before_next.rstrip()
        self.assertTrue(before_next.endswith(r"\include{04_19_4_superscalar}"))
        last = (latex / "04_19_4_superscalar.tex").read_text().rstrip()
        self.assertTrue(last.endswith(r"\input{04_19_5_cumulative}"))
        chapter_end = (latex / "04_19_5_cumulative.tex").read_text().rstrip()
        final_table = chapter_end.rsplit(r"\begin{table}", 1)[1]
        self.assertIn(r"\RiscvSuiteRows", final_table)
        self.assertTrue(final_table.endswith(r"\end{table}"))

    def test_retiming_keeps_every_image_and_changes_its_own_period(self):
        cases, _ = self.compute()
        runs = {(c["processor"], c["workload"]): c for c in cases}
        for base, variant in (("issue1", "staged"), ("deep", "retimed")):
            for name in RECORDS["suites"]["rv32i"]["images"]:
                a, b = runs[base, name], runs[variant, name]
                for field in ("cycles", "retired", "image_sha256"):
                    self.assertEqual(a[field], b[field])
                self.assertLess(D(b["time_us"]), D(a["time_us"]))
                self.assertEqual(D(b["time_us"]), D(b["cycles"]) * D(b["mapped_r2r_period_ps"]) / 10**6)
        self.assertEqual(summary.period(RECORDS["designs"]["staged"], "r2r"), D("990.9430"))

    def test_retiming_rejects_one_changed_cycle(self):
        for variant in ("staged", "retimed", "drain5", "drain6", "drain", "fusion", "fusion2"):
            records = deepcopy(RECORDS)
            records["designs"][variant]["cycles"]["coremark"] += 1
            with self.assertRaisesRegex(ValueError, "Retiming changed"):
                list(summary.paired_rows(records))

    def test_feedback_trials_use_their_own_cycles_and_clock(self):
        cases, totals = self.compute()
        rows = {x["processor"]: x for x in totals}
        for base, trial in summary.TRIALS:
            self.assertEqual(rows[trial]["completed"], 22)
            self.assertEqual(rows[trial]["retired"], rows[base]["retired"])
            for case in (r for r in cases if r["processor"] == trial):
                t = summary.period(RECORDS["designs"][trial], "r2r")
                self.assertEqual(D(case["time_us"]), D(case["cycles"]) * t / 10**6)
        # S2 has the faster mapped clock. S3 finishes the suite sooner.
        self.assertLess(D(rows["cycle2"]["mapped_r2r_period_ps"]), D(rows["cycle"]["mapped_r2r_period_ps"]))
        self.assertGreater(D(rows["cycle2"]["total_ms"]), D(rows["cycle"]["total_ms"]))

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
        period_ps = D(1000) - D(str(design["r2r_slack_ps"]))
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

    def test_repaired_one_step_uses_its_own_timing_and_measured_cycles(self):
        cases, _ = self.compute()
        dsp = {r["processor"]: r for r in cases if r["suite"] == "zmmul"}
        fixed = dsp["zmulfix"]
        self.assertEqual(fixed["status"], "completed")
        self.assertEqual((int(fixed["cycles"]), int(fixed["retired"])), (999, 804))
        self.assertEqual(fixed["image_sha256"], dsp["zmul"]["image_sha256"])
        self.assertEqual(fixed["cycles"], dsp["zpipe"]["cycles"])
        self.assertNotEqual(fixed["mapped_r2r_period_ps"], dsp["zpipe"]["mapped_r2r_period_ps"])
        self.assertEqual(D(fixed["time_us"]), D(999) * D("2856.0623") / 10**6)
        self.assertNotEqual(RECORDS["designs"]["zmul"]["rtl_sha256"],
                            RECORDS["designs"]["zmulfix"]["rtl_sha256"])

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
                for field in ["mapped_r2r_MHz", "mapped_all_MHz", "geomean_ipc", "total_ms", "total_speedup"]:
                    self.assertEqual(row[field], "")


    def test_r2r_alone_sets_performance_and_all_path_is_reported(self):
        cases, totals = self.compute()
        for processor in ("pair32", "zfe", "drain"):
            with self.subTest(processor=processor):
                case = next(c for c in cases if c["processor"] == processor)
                total = next(r for r in totals if r["processor"] == processor)
                design = RECORDS["designs"][processor]
                r2r_period = D(1000) - D(str(design["r2r_slack_ps"]))
                all_period = D(1000) - D(str(design["all_path_slack_ps"]))
                for row in (case, total):
                    self.assertEqual(D(row["mapped_r2r_period_ps"]), r2r_period)
                    self.assertEqual(row["mapped_r2r_MHz"], f"{D(1_000_000) / r2r_period:.6f}")
                    self.assertEqual(D(row["mapped_all_period_ps"]), all_period)
                    self.assertEqual(row["mapped_all_MHz"], f"{D(1_000_000) / all_period:.6f}")

    def test_all_path_slack_only_changes_interface_diagnostics(self):
        original_cases, original_totals = self.compute()
        for processor in ("pair32", "zfe", "drain"):
            with self.subTest(processor=processor):
                records = deepcopy(RECORDS)
                records["designs"][processor]["all_path_slack_ps"] = str(
                    D(str(records["designs"][processor]["all_path_slack_ps"])) - D(100)
                )
                cases, totals = summary.compute(PROFILES, records)
                # Include *all* runs and references. A change to zfe
                # must leave every other Zmmul speedup intact as well.
                for old, new in zip(original_cases + original_totals, cases + totals, strict=True):
                    changed = {key for key in old if old[key] != new[key]}
                    allowed = {"mapped_all_period_ps", "mapped_all_MHz"}
                    self.assertEqual(changed, allowed if old["processor"] == processor else set())

    def test_all_path_cannot_be_faster_than_internal_r2r(self):
        records = deepcopy(RECORDS)
        design = records["designs"]["pair32"]
        design["all_path_slack_ps"] = str(D(str(design["r2r_slack_ps"])) + D("0.0001"))
        with self.assertRaises(ValueError):
            self.compute(records)

    def test_balancing_keeps_cycles_and_measures_the_original_path(self):
        pairs = list(summary.paired_rows(RECORDS))
        pair = next(p for p in pairs if p["variant"] == "balanced")
        self.assertEqual(pair["baseline"], "combined")
        self.assertEqual(D(pair["ipc_pct"]), 0)
        self.assertEqual(pair["clock_pct"], pair["rate_pct"])
        self.assertEqual(RECORDS["designs"]["balanced"]["cycles"],
                         RECORDS["designs"]["combined"]["cycles"])

    def test_depth_uses_quad32_and_does_not_divide_geomeans_for_total_time(self):
        cases, _ = self.compute()
        pair = next(p for p in summary.paired_rows(RECORDS) if p["variant"] == "deep")
        self.assertEqual(pair["baseline"], "quad32")

        def elapsed(processor):
            return sum(D(c["time_us"]) for c in cases if c["processor"] == processor)

        expected = elapsed("quad32") / elapsed("deep")
        self.assertEqual(pair["total_speedup"], f"{expected:.8f}")
        self.assertNotEqual(pair["rate_pct"], f"{100 * (expected - 1):.6f}")


if __name__ == "__main__":
    unittest.main()
