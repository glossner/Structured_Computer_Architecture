"""Check the cohorts, worked answers and joins against the Chapter 19 records."""

from pathlib import Path
import unittest

import weighting_tables as w


class WeightingTests(unittest.TestCase):
    def test_scan_totals(self):
        data = w.read()
        self.assertEqual(w.render(data), (Path(__file__).parent / "ilp/weighting.tex").read_text())
        for isa, expected in [
            ("rv32i", (51565, 11822, 33757, 235907055, 85514585, 167385540, 61209948, 148911759)),
            ("rv32i_zmmul", (49559, 11425, 32702, 142258321, 42904598, 94271278, 36948010, 92282326)),
        ]:
            rows = [r for r in data["blocks"] if r["isa"] == isa]
            counts = []
            for p in "sd":
                counts.extend([w.total(rows, p + "words"), w.total(rows, p + "blocks"),
                               sum(w.total(rows, p + f"ren4g{i}") for i in range(1, 5))])
            self.assertEqual((*counts, w.total(rows, "w4n32"), w.total(rows, "latFour")), expected)

    def test_worked_answers(self):
        data = w.read()
        clocks = {r["name"]: int(r["cycles"]) for r in data["tag"] if r["build"] == "o1"}
        top = sorted(clocks, key=clocks.get, reverse=True)[:4]
        self.assertEqual(top, ["edn", "matmult-int", "cubic", "nbody"])
        self.assertEqual(sum(clocks[k] for k in top), 209824251)
        self.assertEqual(round(50 * clocks["coremark"] / sum(clocks.values()), 3), 0.162)
        for core, change in [("tag", (50500, 29026, 639)), ("mulflow", (-72939, -9005, -238))]:
            o3, unroll = [r for r in data["runs"] if r["core"] == core and r["build"] != "o1"]
            self.assertEqual(tuple(int(unroll[k]) - int(o3[k])
                                   for k in ("cycles", "retired", "redirects")), change)
            self.assertGreater(int(unroll["text"]), 3 * int(o3["text"]))

    def test_reject_wrong_scope_or_stream(self):
        for kind, i, key in [("blocks", 0, "name"), ("blocks", 19, "isa"),
                             ("blocks", 25, "trace"), ("blocks", 37, "dren4g1"),
                             ("blocks", 0, "latFour"), ("runs", 0, "cycles"),
                             ("runs", 2, "image"), ("runs", 5, "crcstate")]:
            data = w.read()
            data[kind][i][key] = "0"
            with self.subTest(kind=kind, index=i, key=key), self.assertRaises(ValueError):
                w.render(data)
