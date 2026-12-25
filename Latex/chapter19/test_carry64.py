"""Cross-check the new clocks, guest traces and two distinct read ports."""
import unittest
import carry64_tables as ct


class CarryStudy(unittest.TestCase):
    def setUp(self):
        self.d = ct.read()

    def test_spans(self):
        _, samples, fir = ct.check(self.d)
        for core, clocks in (("flow64",2053), ("pfinish",2818),
                             ("pulse64",1861), ("surge64",1939)):
            r = samples[core,"fir-taps"]
            self.assertEqual(int(r["retirement_span"]), clocks)
            self.assertEqual(int(r["retire0"]), clocks - 1792)
        self.assertEqual(fir["pulse64","o1"]["kernel_cycles"], "6387")
        self.assertEqual(fir["pulse64","o3"]["kernel_cycles"], "6188")

    def reject(self, table, column, bad):
        self.d[table][0][column] = bad
        with self.assertRaises(ValueError):
            ct.check(self.d)

    def test_trace(self):
        self.reject("fir", "trace", "different")

    def test_grants(self):
        self.reject("products", "issue4", "0")

    def test_setup(self):
        self.reject("timing", "setup", "0")

    def test_attempts(self):
        self.reject("ports", "successful", "0")

    def test_port(self):
        row = next(r for r in self.d["probes"] if r["test"] == "isolated" and
                   r["wait"] == "0" and r["region"] == "striped")
        row.update(single="2", dual="63")
        with self.assertRaises(ValueError):
            ct.check(self.d)

    def test_timer(self):
        self.reject("observed", "first", "0")

    def test_stack(self):
        self.reject("observed", "whole_rasHit", "0")
