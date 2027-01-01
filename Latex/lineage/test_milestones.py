import unittest
from collections import Counter

from milestones import observations, compare_row, render


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = observations()

    def test_coverage(self):
        self.assertEqual(Counter(k for k, v in self.rows), {
            "RV32 short": 53, "RV32 GU": 54, "RV64 short": 13,
            "RV64 GU": 5, "RV64 shared": 25,
        })
        for r in self.rows.values():
            self.assertAlmostEqual(float(r["ipc"]) * float(r["cpi"]), 1)
            if r["repeat_r2r_ps"]:
                self.assertAlmostEqual(float(r["repeat_r2r_ms"]),
                                       float(r["repeat_r2r_ps"]) * r["clocks"] / 1e9)
                self.assertGreaterEqual(float(r["repeat_all_ps"]), float(r["repeat_r2r_ps"]))

    def test_same_name_different_harness(self):
        whole = self.rows["RV64 short", "paired"]
        timer = self.rows["RV64 GU", "paired"]
        self.assertEqual((whole["clocks"], timer["clocks"]), (315194, 26899101))
        self.assertEqual((timer["repeat_r2r_ms"], timer["delta_clocks"]), ("", ""))
        with self.assertRaisesRegex(ValueError, "unmatched mode"):
            compare_row(timer.copy(), whole)
        for field in ("elf_sha256", "retired"):
            with self.assertRaisesRegex(ValueError, "unmatched " + field):
                compare_row(timer.copy(), {**timer, field: whole[field]})

    def test_no_imputed_clock_or_parent(self):
        for k in ("braid64", "knot64"):
            row = self.rows["RV32 GU", k]
            self.assertEqual((row["repeat_r2r_ps"], row["repeat_all_ms"]), ("", ""))
        self.assertEqual(self.rows["RV32 GU", "pulse64"]["delta_clocks"], "")
        self.assertEqual(self.rows["RV32 GU", "knot64"]["clocks"], 9048447)

    def test_signed_differences(self):
        for key, difference in [("confluence", 86730), ("relay1", 49571),
                                ("relay2", -571), ("tide10", 537916),
                                ("cairn10/miss", -783437)]:
            self.assertEqual(self.rows["RV64 shared", key]["delta_clocks"], difference)

    def test_panels(self):
        files = render()
        self.assertIn("3.0782", files["rv32-gu.tex"])
        self.assertEqual(self.rows["RV32 GU", "weave64"]["delta_clocks"], 1)
        self.assertIn(r"+4.5\cdot 10^{-6}", files["rv32-gu.tex"])
        self.assertNotIn("+0.0000$", files["rv32-gu.tex"])
        self.assertIn("6.0858", files["rv64-shared.tex"])
        self.assertNotIn("34,359,338", files["rv64-short.tex"])
