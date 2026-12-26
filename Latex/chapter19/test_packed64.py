"""Check that a mixed workload, wrong timing boundary or damaged witness fails."""
import unittest
from decimal import Decimal
from packed64_tables import check, read


class PackedTests(unittest.TestCase):
    def test_receipts(self):
        check(read())

    def test_worked_budgets(self):
        d = read()
        records = {(v["core"], v["key"]):v for v in d["observed"]}
        periods = {t["name"]:Decimal(t["r2r"]) for t in d["timing"]}

        def clocks(core):
            return int(records[core, "gzu"]["cycles"])

        # At 12/5 IPC, the largest qualifying integer clock count is floor(5N/12).
        for core, key, margin in (("turn64", "gzu", -7506),
                                  ("span64", "gzu", 986877),
                                  ("span64", "gzu-validation", 931960)):
            row = records[core, key]
            self.assertEqual(5*int(row["retired"])//12 - int(row["cycles"]), margin)
        self.assertEqual(clocks("pool64") - clocks("pool128"), 92410)
        self.assertEqual(clocks("turn64") - clocks("span64"), 994383)
        self.assertEqual(int(records["span64", "gzu"]["linked"]), 1000930)
        for core, expected in (("pivot64", "21.821"), ("harp64", "62.706"),
                               ("turn64", "62.904"), ("span64", "63.995")):
            ms = clocks(core)*periods[core]/10**9
            self.assertEqual(f"{ms:.3f}", expected)
        tie = clocks("pivot64")*periods["pivot64"]/clocks("span64")
        self.assertEqual(round(tie), 2055)

    def test_direction_replay(self):
        d = read()
        sweep = {(v["key"], v["rows"], v["bits"], v["fold"], v["scheme"]):int(v["miss"])
                 for v in d["hashed"]}
        for key, before, after in (("gzu", 288555, 209224),
                                   ("gzu-validation", 295539, 221095)):
            self.assertEqual(sweep[key, "256", "2", "0", "0"], before)
            self.assertEqual(sweep[key, "512", "10", "8", "2"], after)
        changes = {v["core"]:int(v["redirects"]) for v in d["observed"] if v["key"]=="gzu"}
        self.assertEqual(changes["flight64"] - changes["harp64"], 134285)

    def test_invalid(self):
        for group, field, value in (
            ("refs","crcfinal","1"),
            ("refs","version","other"),
            ("observed","cycles","11605557"),
            ("observed","image","unrelated"),
            ("observed","ready2","0"),
            ("observed","retire4","0"),
            ("observed","trace","unmatched"),
            ("depth","arcs","1"),
            ("timing","overall","666.67"),
            ("timing","r2r","500"),
            ("fir","trace","unmatched"),
            ("manifest","prf","32"),
            ("products","trace_sha256","changed"),
            ("memory","instructions","99"),
            ("direction","branches","0"),
            ("path","clocks","9"),
            ("observed","linked","1"),
            ("links","linked","5"),
            ("prefix","noCredits","77"),
            ("lineage","slots","0"),
            ("revisions","wait","0"),
            ("rejected","classification","accepted"),
            ("regeneration","measured","missing"),
        ):
            with self.subTest(group=group, field=field):
                d = read()
                d[group][0][field] = value
                with self.assertRaises(ValueError):
                    check(d)
