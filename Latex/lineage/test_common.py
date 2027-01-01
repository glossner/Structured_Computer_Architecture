"""Regression checks for the closing comparison and cross-chapter index."""
import unittest

from common import closing, elapsed, panels, render, source, summary


class CoreMarkIndex(unittest.TestCase):
    def test_same_work_two_spans(self):
        results = closing()
        for letter, saving in (("P", 236149), ("V", -8953)):
            solo, pair = results[1, letter], results[2, letter]
            self.assertEqual(pair["work"], 2 * solo["work"])
            self.assertEqual(pair["first"] - pair["miss"], saving)
            self.assertNotEqual(pair["linked"], solo["linked"])
            self.assertEqual(pair["gu"], solo["gu"])

    def test_reject_duplicate_hart_and_wrong_endpoint(self):
        pair = source(20, "pooled/pairs")[0]
        a, b = [x for x in source(20, "pooled/harts")
                if (x["image"], x["prefer"]) == (pair["image"], pair["prefer"])]
        with self.assertRaisesRegex(ValueError, "hart pair"):
            elapsed([a, a], pair)
        with self.assertRaisesRegex(ValueError, "hart span"):
            elapsed([a, dict(b, last=str(int(b["last"]) + 1))], pair)
        with self.assertRaisesRegex(ValueError, "pair span"):
            elapsed([a, b], dict(pair, makespan=pair["whole"]))

    def test_reject_cross_panel_comparison(self):
        groups = panels(closing())
        a, b, c, d, e, f = groups.values()
        self.assertEqual(d[0][2], e[0][2])
        self.assertNotEqual(d[0][1], e[0][1])
        e.append(d[0])
        with self.assertRaisesRegex(ValueError, "mixed image or interval"):
            summary(groups)

    def test_unmeasured_times_are_blank(self):
        table = render()["chapter21/coremark.tex"]
        self.assertEqual(table.count(r"\multicolumn"), 6)
        self.assertIn("Knot64 & 9,048,447 & 3.0782 & --- & --- & ---", table)
        self.assertIn("Fetch/execute (FE) & 874,891 & 1.0000 & 1,383.1 & 1,520.7 & 1.210", table)
        self.assertIn("Cairn10 Miss & 9,790,484 & 7.0189 & --- & --- & ---", table)
