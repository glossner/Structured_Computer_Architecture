"""Check the separate ISA cohorts, the GU timer interval and paired speedups."""
from decimal import Decimal as D
from pathlib import Path
import unittest

from summary import csv_text
from weighting_tables import rows
import scalar_zmmul_tables as z


def generate(data):
    return z.render(data, rows("timing.csv"), csv_text)


class ScalarProductTests(unittest.TestCase):
    def test_pairs(self):
        output = generate(z.read())
        for name, content in output.items():
            self.assertEqual(content, (Path(__file__).parent / name).read_text())
        pairs = z.index(rows("scalar_zmmul/comparisons.csv"), "core build")
        self.assertEqual(len(pairs), 29)
        self.assertEqual([c for (c, b), r in pairs.items() if b == "o1" and D(r["speedup"]) < 1],
                         ["tag", "simul1"])
        self.assertEqual(sum(int(r["harts"]) for r in pairs.values() if r["build"] == "o1"), 33)
        smt = pairs["simul4", "o1"]
        self.assertEqual((smt["z_retired"], smt["z_cycles"]), ("1430020", "1158801"))
        self.assertEqual(pairs["issue1", "o1"]["speedup"], "2.2845411")
        perf, val = z.read()["hundred"]
        self.assertEqual((perf["retired"], perf["cycles"]), ("27853338", "56526164"))
        self.assertEqual(val["retired"], "27880413")
        self.assertEqual(round(72282530 * 676.1512 / int(perf["cycles"]), 2), 864.62)

    def test_reject_changed_evidence(self):
        for table, index, field in [
                ("short", 0, "cycles"), ("short", 2, "hart_cycles"), ("short", 3, "image"),
                ("short", 5, "retired"), ("short", -1, "trace"), ("hundred", 0, "retire0"),
                ("hundred", 0, "begin"), ("hundred", 1, "trace"), ("hundred", 1, "issue1"),
                ("simulators", 2, "control_checkout"), ("mapped", 4, "netlist"), ("legacy_mapped", 1, "overall"),
                ("legacy", 12, "signature"), ("legacy", 41, "spike_retired")]:
            with self.subTest(table=table, field=field):
                data = z.read()
                data[table][index][field] = "0"
                with self.assertRaises(ValueError):
                    generate(data)
