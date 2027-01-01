"""Check the distinction between single-hart service and equal work."""
import json
import unittest

import replay_tables as rt
import replay_smt as smt
import smt_tables


class SimulRepeat(unittest.TestCase):
    def setUp(self):
        path = rt.DATA / "smt"
        self.data = smt_tables.read()
        self.old = self.data["timing"]
        for key in ("timing", "stages", "energy"):
            self.data[key] = rt.rows(path / f"smt-{key}.csv")
        self.d7 = rt.unique(rt.rows(rt.DATA / "mapping.csv"), "processor")["drain"]
        self.points = json.loads((path / "receipts.json").read_text())
        self.clocks = self.check()

    def check(self):
        return smt.check_clocks(self.old, self.data["timing"], self.points, self.d7)

    def test_elapsed_time(self):
        smt.reprice(self.data, self.clocks)
        suite = [w for w in self.data["work"] if w["cohort"] == "suite"]
        for row in suite:
            n = int(row["harts"])
            batches = [b for b in self.data["batches"] if b["batch"].startswith("copies-")
                       and int(b["harts"]) == n]
            cycles = sum(int(b["cycles"]) for b in batches) * (4//n)
            self.assertEqual((len(batches), int(row["jobs"]), int(row["retired"])),
                             (22, 88, 947209132))
            self.assertEqual(cycles, int(row["cycles"]))
            for field, path in (("r2r_ms", "r2r"), ("all_ms", "overall")):
                self.assertAlmostEqual(cycles*float(self.clocks[n][path])/1e9, float(row[field]))
        self.assertEqual([round(float(w["r2r_ms"]), 2) for w in suite],
                         [1603.43, 905.16, 593.21])

    def test_mixed_hart_missing(self):
        self.data["harts"].pop()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            smt.reprice(self.data, self.clocks)

    def test_repeat_factor(self):
        self.data["work"][0]["repeats"] = "1"
        with self.assertRaisesRegex(ValueError, "Batch count"):
            smt.reprice(self.data, self.clocks)

    def test_clock_crossed(self):
        self.clocks[2]["r2r"] = self.clocks[1]["r2r"]
        with self.assertRaises(ValueError):
            self.check()

    def test_wrong_d7(self):
        self.points["drain"]["netlist_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            self.check()

    def test_pin_coverage(self):
        self.data["energy"][0]["other_pins"] = "0"
        with self.assertRaisesRegex(ValueError, "Cell inputs"):
            smt.check_energy(self.data, self.clocks, self.points)
