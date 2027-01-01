"""Check that the small SOR interval cannot silently become a sixth program."""
import json
import unittest

import replay_fp as fp
import replay_tables as rt


class FloatingReplay(unittest.TestCase):
    def setUp(self):
        root = rt.BASE / "deepfp"
        self.meta = json.loads((root / "provenance.json").read_bytes())
        self.proof = json.loads((rt.DATA / "fp.json").read_bytes())
        self.original = fp.index(rt.rows(root / "hardware.csv"))
        self.first = fp.index([r for r in rt.rows(root / "times.csv") if r["core"] == "fp1"])
        self.period, = [r for r in rt.rows(root / "timing.csv") if r["name"] == "fp1"]

    def compute(self):
        return fp.compare(self.proof, self.original, self.first, self.period, self.meta)

    def test_scopes_and_totals(self):
        records, tex = self.compute()
        self.assertEqual(sum(r["cycles"] for r in records
                             if r["build"] == "o1" and r["scope"] == "program"), 29612072)
        self.assertIn("103,507", tex[2])
        self.assertIn("28,829,588", tex[3])

    def test_reject_enclosing_harness(self):
        self.first["o3", "sor"]["cycles"] = self.original["o3", "sor"]["cycles"]
        with self.assertRaisesRegex(ValueError, "interval"):
            self.compute()

    def test_reject_trace_substitution(self):
        self.proof["work"][0]["trace_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "workload"):
            self.compute()

    def test_reject_mixed_provenance(self):
        self.proof["prior_signatures"]["rtl2"]["waits"] = [0]
        with self.assertRaisesRegex(ValueError, "ACT"):
            self.compute()
