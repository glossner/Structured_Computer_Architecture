from decimal import Decimal as D
import unittest

import replay_budgets as rb
from replay_tables import BASE, rows


class CaptureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old, cls.new, cls.paths, cls.maps = rb.collect(BASE, rows)

    def test_coverage(self):
        self.assertEqual(sum(int(x["registers"]) for a in self.new.values() for x in a.values()),
                         1091284)
        self.assertEqual(sum(rb.peak(self.old[k]) != rb.peak(self.new[k]) for k in self.old), 11)
        for k in self.new:
            missing = {"atFinish"} if k in {"mul4a", "mul4b", "mul4", "muladd"} else set()
            self.assertEqual(self.old[k].keys() - self.new[k].keys(), missing)
            self.assertFalse(self.new[k].keys() - self.old[k].keys())

    def test_three_cuts(self):
        a, b, c = [self.paths[key] for key in rb.LOCAL.values()]
        self.assertEqual([rb.budget(r) for r in (a, b, c)],
                         list(map(D, ("876.8742", "751.7762", "399.1177"))))
        self.assertEqual((b["levels"], c["levels"]), ("25", "14"))
        self.assertEqual(rb.budget(self.old["mul4b"]["results"]), D("649.3826"))
        self.assertEqual(rb.budget(self.new["mul4"]["results"]), D("498.1734"))
        self.assertEqual(rb.peak(self.new["mul4"]), "operands")
        self.assertEqual(rb.peak(self.new["mul4b"]), "results")
        self.assertEqual(self.maps["mul4"]["first_r2r_ps"], self.maps["mul4b"]["first_r2r_ps"])
        self.assertEqual((rb.budget(b) - self.maps["mul4"]["repeat_r2r_ps"]) *
                         63286 / 10**6, D("6.093112794"))

    def test_target_lookup(self):
        records = rows(BASE / "targets/suite.csv")
        def observation(k):
            return {(r["name"], r["build"]): (r["image_sha256"], r["trace"], int(r["cycles"]))
                    for r in records if r["core"] == k}
        a, b = observation("btb"), observation("btbif")
        self.assertEqual(a, b)
        self.assertEqual(len(a), 43)
        for build, total in [("o1", 471689718), ("o3", 469477803)]:
            self.assertEqual(sum(v[2] for k, v in a.items() if k[1] == build), total)
        for key, fetch in (("btb", "728.8853"), ("btbif", "653.9778")):
            self.assertEqual(rb.budget(self.new[key]["fetch"]), D(fetch))
            self.assertEqual(self.maps[key]["repeat_r2r_ps"], D("729.6048"))
            self.assertEqual(self.maps[key]["repeat_r2r_path"], "pc[2] -> indirect_tag_1[0]")
        d, f = [self.new[k]["indirect"] for k in ("btb", "btbif")]
        self.assertEqual((d["registers"], f["registers"]), ("2077", "2081"))
        for field in d.keys() - {"registers"}:
            self.assertEqual(d[field], f[field], field)

    def test_reject_inconsistent_budget(self):
        with self.assertRaisesRegex(ValueError, "Register path accounting"):
            rb.budget(dict(self.paths["pair64"], cq_ps="0"))

    def test_reject_omitted_register(self):
        bad = self.new["mul4"].copy()
        bad["results"] = dict(bad["results"], registers="1")
        with self.assertRaisesRegex(ValueError, "state coverage"):
            rb.verify({"mul4": bad}, self.maps, "repeat")


if __name__ == "__main__":
    unittest.main()
