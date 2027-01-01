"""Reject incomplete diagnostics and distinguish an invalid circuit from a slow one."""
import csv
from decimal import Decimal as D
from io import StringIO
import unittest

import replay_legacy as lab
import replay_tables as rt


class LegacyComparison(unittest.TestCase):
    def render(self, edit=None):
        def load(path):
            rows = rt.rows(path)
            if edit is not None:
                edit(path.name, rows)
            return rows
        return lab.render(rt.BASE, load, rt.csv_text)

    def test_completed_time_requires_a_working_product(self):
        data = self.render()
        rows = list(csv.DictReader(StringIO(data["legacy/times.csv"])))
        self.assertEqual(len(rows), 42)
        for r in rows:
            self.assertEqual(r["fixed_all_ns"] == "", r["core"] == "cache")
            self.assertEqual(r["fixed_r2r_ns"] == "", r["core"] == "cache")
        r, = [r for r in rows if r["core"] == "cache" and
              lab.fixtures(r) == "legacy_dot-rv32i_zmmul"]
        self.assertEqual(D(r["fresh_r2r_ns"]), D("1846.5285") * 205 / 1000)
        self.assertEqual(D(r["fresh_all_ns"]), D("1965.806") * 205 / 1000)
        self.assertNotIn("468.61", data["legacy/rows.tex"])

    def test_reject_promoted_timeout(self):
        def promote(name, rows):
            if name == "maps.csv":
                for r in rows:
                    r["status"] = "replay"
        with self.assertRaisesRegex(ValueError, "eligibility"):
            self.render(promote)

    def test_reject_wrong_case_or_trace(self):
        for field in ("elf", "expected", "observed", "log_sha256", "netlist_sha256", "clocks"):
            def change(name, rows):
                if name == "postmap.csv":
                    rows[-1][field] = "1" * 64
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.render(change)

    def test_reject_lost_run_and_duplicate(self):
        for file in ("legacy.csv", "maps.csv", "postmap.csv"):
            def change(name, rows):
                if name == file:
                    rows[-1] = rows[0]
            with self.subTest(file=file), self.assertRaisesRegex(ValueError, "Repeated"):
                self.render(change)

    def test_reject_input_substitution(self):
        def change(name, rows):
            if name == "maps.csv":
                rows[0]["rtl_sha256"] = rows[1]["rtl_sha256"]
        with self.assertRaisesRegex(ValueError, "fixed-RTL"):
            self.render(change)
