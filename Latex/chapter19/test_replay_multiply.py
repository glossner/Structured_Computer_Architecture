"""Check last-hart accounting, clock assignment and the two fixed-image comparisons."""
import csv
from decimal import Decimal as D
import json
import unittest

import replay_multiply as lab
import replay_tables as tables


class MultiplyReplay(unittest.TestCase):
    def setUp(self):
        study = tables.BASE / "scalar_zmmul"
        self.points = json.loads((tables.DATA / "multipliers.json").read_text())["measurements"]
        self.samples = tables.rows(study / "short.csv")
        self.first = tables.rows(study / "comparisons.csv")

    def test_same_software_two_machines(self):
        rendered = lab.render(tables.BASE, tables.rows, tables.csv_text)["multiplier_times.csv"]
        rows = list(csv.DictReader(rendered.splitlines()))
        self.assertEqual(len(rows), 29)
        tag, = [r for r in rows if (r["build"], r["core"]) == ("o1", "tag")]
        for col, period, cycles in (("base_us", "697.6048", 1149899),
                                    ("soft_us", "1245.0594", 1149899),
                                    ("hard_us", "1245.0594", 762863)):
            self.assertEqual(D(tag[col]), cycles * D(period) / 10**6)
        self.assertGreater(D(tag["soft_us"]), D(tag["hard_us"]))
        self.assertGreater(D(tag["hard_us"]), D(tag["base_us"]))
        self.assertEqual(D(tag["hard_all_us"]), D(tag["hard_us"]))

    def test_scope_and_boundary(self):
        actual = lab.compare(self.points, self.samples, self.first)
        for build, total, before, after in (("o1", 25, 23, 24), ("o3", 4, 3, 3)):
            selected = [x for x in actual if x["build"] == build]
            self.assertEqual(len(selected), total)
            self.assertEqual(sum(D(w["z_us"]) < D(w["base_us"]) for w in self.first
                                 if w["build"] == build), before)
            for boundary in ("r2r_speedup", "all_speedup"):
                self.assertEqual(sum(D(w[boundary]) > 1 for w in selected), after)
        one, = [r for r in actual if r["core"] == "simul1"]
        self.assertGreater(one["base_all_us"], one["base_us"])
        self.assertEqual(one["hard_all_us"], one["hard_us"])
        self.assertEqual(round(one["base_all_us"], 2), D("1373.95"))
        self.assertEqual(round(100 * (1 - one["hard_us"] / one["base_us"]), 1), D("13.5"))

    def test_side_by_side(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        point = self.points["tag"]
        manifest = json.loads((tables.DATA / "multipliers.json").read_text())
        manifest["measurements"] = {"tag": point}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for side in ("control", "product"):
                name = root / ("tag-" + side) / "receipt.json"
                name.parent.mkdir()
                rtl = point[side].copy()
                rtl.pop("rtl")
                report = dict(design=point["top"], rtl_sha256=rtl.pop("rtl_sha256"),
                              view="core", sha256=manifest["mapped_inputs"], mapped_tt=rtl)
                name.write_text(json.dumps(report))
            lab.verify_receipts(manifest, root)
            report["mapped_tt"]["r2r_ps"] = point["control"]["r2r_ps"]
            name.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "tag-product"):
                lab.verify_receipts(manifest, root)

    def test_repeat_rejects_changed_grant_histogram(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from check_repeat_gu import check

        table = tables.BASE / "scalar_zmmul/hundred.csv"
        row = tables.rows(table)[0]
        with TemporaryDirectory() as tmp:
            run = Path(tmp) / row["key"]
            run.mkdir()
            row["issue0"] = str(int(row["issue0"]) + 1)
            (run / "checked.json").write_text(json.dumps(row))
            with self.assertRaisesRegex(ValueError, "issue0"):
                check(run.parent, table)

    def test_matched_long_timers(self):
        rows = lab.hundred(tables.BASE, tables.rows, self.points["tag"]["product"])
        perf, tag, val, tag_val = rows
        self.assertEqual(perf["cycles"] - tag["cycles"], 15756366)
        self.assertEqual(perf["empty"] - tag["empty"], 15134585)
        self.assertEqual(perf["active"] - tag["active"], 621781)
        for a, b in [(perf, tag), (val, tag_val)]:
            self.assertEqual(a["retired"], b["retired"])
            self.assertGreater(a["cycles"], b["cycles"])
            self.assertLess(a["r2r_ms"], b["r2r_ms"])
            self.assertLess(a["all_ms"], b["all_ms"])

    def test_long_retirement_histogram(self):
        def gu(path):
            return [r for r in tables.rows(tables.BASE / path) if r["key"].startswith("gzu")]

        references, flow, tag = map(gu, ("coremark/references.csv", "coremark/observed.csv",
                                        "scalar_zmmul/hundred.csv"))
        flow[0]["retire0"] = "0"
        with self.assertRaisesRegex(ValueError, "retire"):
            lab.long_times(references, flow, tag, {})

    def test_late_hart(self):
        for r in self.samples:
            if r["core"] == "solo4" and r["variant"] == "hard":
                self.assertEqual(max(map(int, r["hart_cycles"].split())), 1158603)
                r["cycles"] = "1158600"
        with self.assertRaisesRegex(ValueError, "Hart finish"):
            lab.compare(self.points, self.samples, self.first)

    def test_same_hardware_cannot_supply_both_maps(self):
        self.points["issue1"]["control"] = dict(self.points["issue1"]["product"])
        with self.assertRaisesRegex(ValueError, "Reused"):
            lab.compare(self.points, self.samples, self.first)

    def test_two_different_software_traces(self):
        next(r for r in self.samples if r["variant"] == "soft")["trace"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "original image"):
            lab.compare(self.points, self.samples, self.first)


if __name__ == "__main__":
    unittest.main()
