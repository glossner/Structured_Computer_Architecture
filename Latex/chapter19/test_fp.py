"""Cross-ISA comparisons must keep one denominator per defined workload."""
import csv
import unittest
from decimal import Decimal as D
from io import StringIO

import fp_tables as fp
from summary import csv_text


class FloatingComparison(unittest.TestCase):
    def setUp(self):
        self.data = fp.read()

    def rows(self):
        return list(csv.DictReader(StringIO(fp.render(self.data,csv_text)["deepfp/times.csv"])))

    def test_equal_work_and_regressions(self):
        cases = self.rows()
        self.assertEqual(len(cases),24)
        for opt,cycles in zip(fp.OPTS,(29612072,28829588)):
            rows = [r for r in cases if r["build"]==opt and r["scope"]=="program" and r["core"]=="fp1"]
            self.assertEqual(sum(int(r["cycles"]) for r in rows),cycles)
            self.assertEqual({r["program"] for r in rows if D(r["speedup"])<1},{"cubic","wikisort"})
            for r in rows:
                self.assertEqual(D(r["estimated_ms"]),D(r["cycles"])*D(r["r2r_ps"])/10**9)

    def test_kernel_interval(self):
        r = next(r for r in self.rows() if r["scope"]=="kernel" and r["core"]=="fp1" and r["build"]=="o1")
        self.assertEqual((r["retired"],r["cycles"]),("29860","103507"))

    def test_dropped_run(self):
        self.data["hardware"].pop()
        self.assertRaises(ValueError,self.rows)

    def test_wrong_soft_image(self):
        self.data["soft"][0]["image_sha256"]="0"*64
        self.assertRaises(ValueError,self.rows)

    def test_double_count_integer_callee(self):
        r = self.data["hardware"][0]
        r["tf"]=str(int(r["tf"])+int(r["imul"]))
        self.assertRaises(ValueError,self.rows)

    def test_coremark_is_integer(self):
        self.data["integer"][0]["arch_fp"]="1"
        self.assertRaises(ValueError,self.rows)

    def test_invalid_clock(self):
        self.data["timing"][1]["overall"]="1"
        self.assertRaises(ValueError,self.rows)
