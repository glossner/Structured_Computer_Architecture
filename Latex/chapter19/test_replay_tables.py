"""Exercise the matched rerun and deliberately break links to the reference."""
import unittest
from decimal import Decimal as D
import replay_tables as rt


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.pins = rt.check_inputs()
        self.factors = rt.unique(rt.rows(rt.DATA / "factors.csv"), "id")
        self.mapping = rt.unique(rt.rows(rt.DATA / "mapping.csv"), "processor")
        self.runs = rt.rows(rt.DATA / "runs.csv")
        self.crossed = rt.rows(rt.DATA / "widths.csv")

    def test_product_boundary_and_reference(self):
        table, _ = rt.pair(self.mapping, self.runs)
        keys = [row["core"] for row in rt.rows(rt.BASE / "products" / "archive.csv")]
        self.assertEqual(len(keys), 8)
        self.assertEqual({table[k]["retired"] for k in keys}, {804})
        self.assertEqual(min(keys, key=lambda k: table[k]["replay_ms"]), "mul4")
        self.assertEqual(min(keys, key=lambda k: table[k]["replay_all_ms"]), "mulflow")
        runs = [dict(row, trace="") if row["processor"] == "mul4" else row for row in self.runs]
        with self.assertRaisesRegex(ValueError, "retirement trace"):
            rt.pair(self.mapping, runs)
        self.mapping["mulflow"]["measurements_sha256"] = self.mapping["mul4"]["measurements_sha256"]
        with self.assertRaisesRegex(ValueError, "DSP counters"):
            rt.pair(self.mapping, self.runs)

    def test_same_instructions_after_retiming(self):
        def streams(core):
            return {r["program"]: (r["image_sha256"], r["trace"], r["retired"])
                    for r in self.runs if r["processor"] == core}

        base = streams("deep")
        self.assertEqual(len(base), 22)
        self.assertTrue(all(image and trace for image, trace, _ in base.values()))
        for key in ("retimed", "staged", "cycle1", "cycle2", "cycle"):
            self.assertEqual(streams(key), base)
        cycles = {(r["processor"], r["program"]): r["cycles"] for r in self.runs}
        for program in base:
            self.assertEqual(cycles["deep", program], cycles["retimed", program])
        rows, _ = rt.pair(self.mapping, self.runs)
        self.assertLess(rows["staged"]["prior_ps"], 1000)
        self.assertGreater(rows["staged"]["replay_ps"], 1000)
        self.assertLess(rows["retimed"]["replay_ms"], rows["deep"]["replay_ms"])

    def test_issue_budget_replay(self):
        results, _ = rt.pair(self.mapping, self.runs)
        d5, d6, d7 = [results[k] for k in rt.replay_paths.KEYS[1:]]
        self.assertEqual(d5["replay_ms"], d6["replay_ms"])
        self.assertEqual(d6["replay_ps"] - d7["replay_ps"], D("0.0814"))
        self.assertEqual(round(1000 * (d6["replay_ms"] - d7["replay_ms"]), 2), D("40.36"))
        self.assertEqual(D(d7["replay_um2"]) - D(d6["replay_um2"]), D("18.99774"))
        self.assertEqual(int(self.mapping["drain"]["flops"]) -
                         int(self.mapping["drain6"]["flops"]), 7)
        self.assertEqual({results[k]["cycles"] for k in rt.replay_paths.KEYS}, {495877773})
        for k in rt.replay_paths.KEYS:
            def items(key):
                return {(r["program"], r["cycles"], r["retired"], r["trace"], r["image_sha256"])
                        for r in self.runs if r["processor"] == key}
            self.assertEqual(items(k), items("drain"))

    def test_break_issue_path_links(self):
        records = rt.rows(rt.DATA / "issue_paths.csv")
        for field in ("r2r_ps", "r2r_path", "netlist_sha256", "measurements_sha256",
                      "delay_ps", "fanout", "slew_ps", "load_ff"):
            with self.subTest(field=field):
                mapping = {k: dict(v) for k, v in self.mapping.items()}
                trial = [dict(r) for r in records]
                if field == "netlist_sha256":
                    mapping["drain6"][field] = mapping["drain5"][field]
                elif field in mapping["drain6"]:
                    mapping["drain6"][field] = "0"
                else:
                    next(r for r in trial if r["processor"] == "drain6")[field] = "777"
                with self.assertRaises(ValueError):
                    rt.replay_paths.check(trial, mapping)

    def test_linked_fusion_controls(self):
        table, _ = rt.pair(self.mapping, self.runs)
        records = rt.rows(rt.DATA / "pairs.csv")
        controls = {k: rt.rows(rt.BASE / k / "controls.csv") for k in ("calls", "indexed")}
        times = rt.replay_pairs.check(records, controls, table)
        self.assertEqual(len(times), 30)
        for k in ("fusion", "fusion2"):
            self.assertEqual(table[k]["cycles"], table["drain"]["cycles"])
            self.assertGreater(table[k]["replay_ms"], table["drain"]["replay_ms"])
        for link in ("no-relax", "relax"):
            loop = {t["core"]: t["repeat_us"] for t in times if
                    t["image"] == link and t["wait"] == "0"}
            self.assertLess(loop["fusion2"], loop["drain"])
            self.assertLess(loop["drain"], loop["fusion"])
        a, b = table["drain"], table["indexed"]
        self.assertEqual(a["replay_ps"], b["replay_ps"])
        self.assertEqual(a["cycles"] - b["cycles"], 1793993)
        self.assertEqual(round(a["replay_ms"] - b["replay_ms"], 3), D("1.179"))
        for key in ("fields", "observed", "sig", "binary", "core"):
            with self.subTest(field=key), self.assertRaises(ValueError):
                trial = [dict(r) for r in records]
                trial[0][key] = "0" * 64
                rt.replay_pairs.check(trial, controls, table)

    def test_bypass_break_even(self):
        rows, _ = rt.pair(self.mapping, self.runs)
        s0, s1, s2, s3 = (rows[k] for k in ("staged", "cycle1", "cycle2", "cycle"))
        for view in ("prior", "replay"):
            period, time = view + "_ps", view + "_ms"
            self.assertLess(s1[period], s0[period])
            self.assertGreater(s1[time], s0[time])
            self.assertGreater(s3[period], s2[period])
            self.assertLess(s3[time], s2[time])
        limit = s2["replay_ps"] * s2["cycles"] / s3["cycles"]
        self.assertEqual(round(limit, 2), D("771.58"))
        self.assertEqual(round(limit - s3["replay_ps"], 2), D("158.41"))

    def test_paired_decision(self):
        summary, _ = rt.pair(self.mapping, self.runs)
        narrow, wide = summary["issue2"], summary["issue3"]
        self.assertEqual(narrow["retired"], wide["retired"])
        self.assertLess(wide["cycles"], narrow["cycles"])
        self.assertLess(wide["prior_ms"], narrow["prior_ms"])
        self.assertGreater(wide["replay_ms"], narrow["replay_ms"])
        self.assertEqual(round(narrow["replay_ms"] * 10**9 / wide["cycles"], 2),
                         D("2107.34"))
        self.assertNotIn("zmul", summary)
        for key in rt.WIDTH:
            self.assertEqual(summary[key]["replay_ps"], D(summary[key]["all_ps"]))

    def test_early_redirect_budget(self):
        summary, _ = rt.pair(self.mapping, self.runs)
        keys = ("specu", "unified", "early", "combined")
        self.assertEqual({summary[k]["retired"] for k in keys}, {236802283})
        a, b = summary["unified"], summary["combined"]
        self.assertEqual(a["cycles"] - b["cycles"], 37948376)
        self.assertEqual(round(a["replay_ms"] * 10**9 / b["cycles"], 2), D("1778.57"))
        for field in ("prior_ms", "replay_ms"):
            self.assertEqual(min(keys, key=lambda k: summary[k][field]), "unified")
        self.assertEqual(min(keys, key=lambda k: summary[k]["cycles"]), "combined")

    def test_balancing_changes_the_timing_result(self):
        summary, _ = rt.pair(self.mapping, self.runs)
        def captures(name):
            return {r['program']: (r['image_sha256'], r['retired'], r['cycles'], r['trace'])
                    for r in self.runs if r['processor'] == name}
        self.assertEqual(len(captures('balanced')), 22)
        self.assertEqual(captures('balanced'), captures('combined'))
        b, u = summary['balanced'], summary['unified']
        for field in ('prior_ms', 'replay_ms'):
            self.assertLess(b[field], summary['combined'][field])
        self.assertEqual(round(b['prior_ms'] - u['prior_ms'], 2), D('10.51'))
        self.assertEqual(round(u['replay_ms'] - b['replay_ms'], 2), D('7.23'))
        self.assertEqual(self.mapping['balanced']['comparison'], 'age subtraction checked')

    def test_window_tradeoff(self):
        summary, _ = rt.pair(self.mapping, self.runs)
        small, large = (summary[k] for k in ("quad32", "quad64"))
        self.assertEqual(large["retired"], small["retired"])
        self.assertEqual(small["cycles"] - large["cycles"], 672598)
        self.assertEqual(round(small["replay_ms"] * 10**9 / large["cycles"], 2),
                         D("2715.18"))
        for key in ("prior_ms", "replay_ms", "replay_all_ms"):
            self.assertGreater(large[key], small[key])
        self.assertGreater(large["replay_ps"], small["replay_ps"])
        for key in ("pair32", "quad32", "quad64"):
            self.assertGreater(D(summary[key]["all_ps"]), summary[key]["replay_ps"])

    def test_unrestricted_time(self):
        summary, programs = rt.pair(self.mapping, self.runs)
        for key, aggregate in summary.items():
            group = [r for r in programs if r["processor"] == key]
            for prefix in ("prior", "replay"):
                total_us = sum(r[prefix + "_all_us"] for r in group)
                self.assertEqual(total_us, aggregate[prefix + "_all_ms"] * 1000)
                self.assertGreaterEqual(total_us, aggregate[prefix + "_ms"] * 1000)
        self.assertGreater(summary["fe"]["replay_all_ms"], summary["fe"]["replay_ms"])

    def test_shorter_period_can_lose(self):
        text = rt.render()["width_rows.tex"]
        row = next(line for line in text.splitlines() if line.startswith("0.72 & 0.52"))
        values = row.split(" & ")
        self.assertLess(D(values[2]), D(values[3]))
        self.assertEqual(values[4:6], ["515.68", "499.32"])
        self.assertEqual(values[-1].strip(), r"3 \\")

    def test_evidence(self):
        for name, data in rt.render().items():
            self.assertEqual((rt.DATA / name).read_text(), data, name)

    def test_reject_extra_variable(self):
        self.factors["y72r"]["yosys-abc"] = self.pins["abc"]
        with self.assertRaisesRegex(ValueError, "Extra change"):
            rt.check_factors(self.factors, self.crossed, self.mapping, self.pins)

    def test_no_missing_pair(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            rt.check_factors(self.factors, self.crossed[:-1], self.mapping, self.pins)

    def test_reject_changed_run(self):
        for field in ("cycles", "trace", "image_sha256", "retired", "result"):
            with self.subTest(field=field):
                records = [dict(r) for r in self.runs]
                entry = next(r for r in records if r["processor"] == "issue2")
                entry[field] = "0"
                with self.assertRaises(ValueError):
                    rt.pair(self.mapping, records)

    def test_preserve_timeout(self):
        next(r for r in self.runs if r["processor"] == "zmul")["cycles"] = "500000"
        with self.assertRaisesRegex(ValueError, "timeout"):
            rt.pair(self.mapping, self.runs)


if __name__ == "__main__":
    unittest.main()
