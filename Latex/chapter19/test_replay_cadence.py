"""Mutation checks on the service timeline and the comparative clock."""
import json
import unittest

import replay_cadence as rc
import replay_tables as rt
import throughput_tables as tp


class CadenceReplay(unittest.TestCase):
    def setUp(self):
        path = rt.DATA / "cadence"
        self.data = tp.read()
        self.receipt = json.loads((path / "receipts.json").read_bytes())
        self.timing = rt.rows(path / "timing.csv")
        self.stages = rt.rows(path / "stages.csv")
        self.earlier = rc.earlier_maps(rt.BASE, rt.rows, self.receipt["points"])

    def clocks(self):
        return rc.clocks(self.data, self.receipt["points"], self.timing, self.stages, self.earlier)

    def test_run_boundaries(self):
        rc.counters(self.data, self.receipt["results"], rt.csv_text)
        self.data["shared"][1]["cycles"] = "1"
        with self.assertRaisesRegex(ValueError, "shared"):
            rc.counters(self.data, self.receipt["results"], rt.csv_text)

    def test_changed_trace(self):
        next(x for x in self.data["suite"] if x["core"] == "solo1")["trace"] = "0"*64
        with self.assertRaisesRegex(ValueError, "solo"):
            rc.counters(self.data, self.receipt["results"], rt.csv_text)

    def test_endpoint_coverage(self):
        self.stages.pop()
        with self.assertRaisesRegex(ValueError, "endpoints"):
            self.clocks()

    def test_wrong_period_boundary(self):
        r = next(x for x in self.timing if x["core"] == "solo2")
        r["r2r"] = r["overall"]
        with self.assertRaisesRegex(ValueError, "path"):
            self.clocks()

    def test_reference_to_first_smt_maps(self):
        next(r for r in self.earlier if r["name"] == "simul2")["flops"] = "1"
        with self.assertRaisesRegex(ValueError, "SimulNyte map"):
            self.clocks()

    def test_unrelated_receipt(self):
        self.receipt["points"]["simul1"]["receipt"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "manifest"):
            rc.earlier_maps(rt.BASE, rt.rows, self.receipt["points"])

    def test_two_context_ranking(self):
        reports = rc.compare(self.data, self.clocks(),
                             (rt.BASE / "throughput/concurrent.csv").read_text(), rt.csv_text)
        rows = reports["cadence/rows.tex"]
        self.assertIn("4.936 & 5.399 & 4.900 & 5.359", rows)
        self.assertIn("5.392 & 5.214 & 5.347 & 5.171", rows)


if __name__ == "__main__":
    unittest.main()
