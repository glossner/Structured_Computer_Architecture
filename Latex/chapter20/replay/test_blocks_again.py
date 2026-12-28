"""A valid row must still refer to the correct map, clock boundary and test."""
import json
import unittest

import compare_blocks as cb
import compare_tools as ct


class Recheck(unittest.TestCase):
    def setUp(self):
        self.facts = json.loads((ct.HERE / "short/witness.json").read_bytes())
        self.rows = ct.read(ct.HERE / "blocks.csv")
        self.reports = ct.by(ct.read(ct.HERE / "block_reports.csv"), "name")

    def panel(self):
        return cb.comparison(self.rows, self.reports, self.facts)

    def test_each_block_once(self):
        self.assertEqual(self.panel().count(r"\\"), 12)
        self.assertIn("7,071.80", self.panel())

    def test_wrong_input(self):
        self.facts["original_input_current_map"] = self.facts["pairs"]["short"]["original"]["netlist"]
        with self.assertRaisesRegex(ValueError, "first RTL"):
            self.panel()

    def test_missing_output(self):
        self.facts["short"]["fresh"]["observed"]["io_out_1_valid"] -= 1
        with self.assertRaisesRegex(ValueError, "return"):
            self.panel()

    def test_missing_storage(self):
        next(r for r in self.rows if r["name"] == "intake")["flops"] = "10000"
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.panel()

    def test_swapped_paths(self):
        self.reports["short"]["overall"] = self.reports["short"]["r2r"]
        with self.assertRaisesRegex(ValueError, "Report identity"):
            self.panel()
