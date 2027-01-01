"""Compare both boundaries of each mapping and check the receipt links."""
from decimal import Decimal as D
import json
import unittest

import replay_clocks as clocks
from replay_tables import BASE, rows


class ClockTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = BASE / "replay"
        cls.entries = rows(cls.root / "clock_sources.csv")
        cls.pairs = clocks.assemble(BASE, rows)

    def test_counts(self):
        p = list(self.pairs.values())
        self.assertEqual(len(p), 129)
        self.assertEqual(sum(a["first_r2r_ps"] > a["repeat_r2r_ps"] for a in p), 39)
        self.assertEqual(sum(a["first_r2r_ps"] < a["repeat_r2r_ps"] for a in p), 90)
        self.assertEqual(sum(a["repeat_all_ps"] > a["repeat_r2r_ps"] for a in p), 23)
        same = [a for a in p if a["first_r2r_path"] == a["repeat_r2r_path"]]
        self.assertEqual(len(same), 15)
        self.assertEqual(sum(r["first_flops"] - r["repeat_flops"] == 2 for r in p), 6)
        self.assertEqual(sum(r["first_flops"] == r["repeat_flops"] for r in p), 123)

    def test_identity(self):
        names = {a["repeat_netlist"] for a in self.pairs.values()}
        legacy = {a["netlist_sha256"] for a in rows(self.root / "legacy/maps.csv")
                  if a["stage"] == "fresh"}
        products = json.loads((self.root / "multipliers.json").read_bytes())["measurements"]
        multiply = {a["product"]["netlist_sha256"] for a in products.values()}
        self.assertEqual((len(legacy), len(multiply), len(names | legacy | multiply)), (4, 25, 158))
        self.assertTrue(set(self.pairs).isdisjoint({"cached", "barrel", "knot64", "braid64"}))

    def test_paths(self):
        q = self.pairs["quay64"]
        self.assertEqual(q["repeat_r2r_ps"] - q["first_r2r_ps"], D("2.1653"))
        self.assertEqual(q["first_all_ps"] - q["repeat_all_ps"], D("76.2918"))
        self.assertEqual(q["first_all_path"], "entries_40_a[0] -> events_bypass")
        self.assertEqual(q["repeat_all_path"], "fetch[4] -> entries_57_old[1]")
        self.assertEqual(q["repeat_all_path"], q["repeat_r2r_path"])
        self.assertEqual(self.pairs["span64"]["first_r2r_path"], "ticket_1[0] -> ready[11]")
        self.assertEqual(self.pairs["span64"]["repeat_r2r_path"], "head[1] -> ready[71]")
        self.assertTrue(self.pairs["specu"]["repeat_all_path"].endswith("events_allocated[2]"))

    def test_tampered_receipt(self):
        row = next(a for a in self.entries if a["key"] == "quay64")
        raw = next(a for a in rows(self.root / "clock_additions.csv") if a["key"] == row["key"])
        tools = json.loads((self.root / "inputs.json").read_bytes())["mapped_inputs"]
        m = clocks.typed(raw)
        clocks.authenticate(row, m, tools)
        for bad in (dict(m, all_ps=m["all_ps"] + .0001), dict(m, area_um2=m["area_um2"] + 1),
                    dict(m, r2r_path=["head[1]", "ready[71]"])):
            with self.assertRaisesRegex(ValueError, "mapper receipt"):
                clocks.authenticate(row, bad, tools)
        with self.assertRaisesRegex(ValueError, "mapper receipt"):
            clocks.authenticate(row, m, dict(tools, sta="0" * 64))

    def test_dropped_case(self):
        def partial(p):
            table = rows(p)
            return table[1:] if p.name == "clock_additions.csv" else table

        with self.assertRaisesRegex(ValueError, "Missing clock"):
            clocks.assemble(BASE, partial)


if __name__ == "__main__":
    unittest.main()
