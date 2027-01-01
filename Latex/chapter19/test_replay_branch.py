import csv
from copy import deepcopy
from decimal import Decimal as D
import io
import json
import unittest

import replay_branch as b
from replay_tables import BASE, csv_text, rows


class BranchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.joined, _, _ = b.read_reference(BASE, rows)
        cls.stamps = json.loads((BASE / "replay/branch_checks.json").read_bytes())
        data = b.render(BASE, rows, csv_text)
        cls.points = list(csv.DictReader(io.StringIO(data["branch_programs.csv"])))
        cls.totals = list(csv.DictReader(io.StringIO(data["branch_totals.csv"])))

    def test_counts(self):
        # 19 appearances minus three duplicated controls.
        self.assertEqual(sum(map(len, b.STUDIES.values())), 19)
        self.assertEqual(len(self.points), 16 * 43)
        self.assertEqual(len(self.totals), 32)
        for r in self.totals:
            o1 = r["build"] == "o1"
            self.assertEqual(r["program"], "all22" if o1 else "all21")
            self.assertEqual(int(r["retired"]), 236802283 if o1 else 232590208)
        self.assertEqual([r["build"] for r in self.points if r["program"] == "rv32i_bench"],
                         ["o1"] * 16)

    def test_discordant_control(self):
        def mismatch(path):
            data = rows(path)
            if path == BASE / "throughput/suite.csv":
                next(r for r in data if r["core"] == "ahead")["robFull"] = "-1"
            return data
        with self.assertRaisesRegex(ValueError, "shared control"):
            b.read_reference(BASE, mismatch)

    def test_paired_fetch(self):
        altered = deepcopy(self.stamps)
        altered["btbif"]["measurements"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "BTB parity"):
            b.audit(self.joined, altered)

    def test_prefix_recovery(self):
        sums = {}
        for c in ["checkpoint", "prefix"]:
            points = [r for (build, name), r in self.joined[c].items() if build == "o1"]
            sums[c] = [sum(int(r[f]) for r in points)
                       for f in ("cycles", "canceled", "retiredMisses", "redirects")]
            self.assertEqual(sums[c][:3], [420186075, 173566, 12247173])
            self.assertEqual(sums[c][3], sum(sums[c][1:3]))
        self.assertEqual(sums["checkpoint"], sums["prefix"])

    def test_mapped_times(self):
        clocks = {r["key"]: r for r in rows(BASE / "replay/clock_pairs.csv")}
        for r in self.totals:
            core = r["core"]
            cycles = sum(int(s["cycles"]) for (o, n), s in self.joined[core].items()
                         if r["build"] == o)
            self.assertEqual(int(r["cycles"]), cycles)
            for p in b.TIMES:
                self.assertEqual(D(r[p + "_us"]) * 10**6, D(clocks[core][p + "_ps"]) * cycles)

    def test_credit_tradeoff(self):
        batch = {r["core"]: r for r in self.totals if r["build"] == "o1"}
        self.assertEqual(int(batch["credit64"]["cycles"]) - int(batch["credit"]["cycles"]), 54084)
        for a, z in (("credit64", "credit"), ("ahead", "relay")):
            self.assertLess(D(batch[a]["first_r2r_us"]), D(batch[z]["first_r2r_us"]))
            self.assertGreater(D(batch[a]["repeat_r2r_us"]), D(batch[z]["repeat_r2r_us"]))
        runs = {(r["core"], r["build"], r["program"]): r for r in self.points}
        for key, r in runs.items():
            if key[0] == "credit":
                baseline = runs["credit64", *key[1:]]
                self.assertGreater(D(r["first_r2r_us"]), D(baseline["first_r2r_us"]))
                self.assertLess(D(r["repeat_r2r_us"]), D(baseline["repeat_r2r_us"]))
