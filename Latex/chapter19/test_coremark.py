"""Check the 100-iteration comparisons and reject mismatched evidence."""
from pathlib import Path
import unittest

import coremark_tables as cm


class CoremarkTests(unittest.TestCase):
    def test_intervals(self):
        data = cm.read()
        self.assertEqual(cm.render(data), (Path(__file__).parent / "coremark/panels.tex").read_text())
        refs, hw, models = cm.validate(data)
        self.assertEqual((len(refs), len(hw), len(models)), (14, 10, 7))
        self.assertEqual(sum(r["split"] for r in hw.values()), 0)
        self.assertEqual(set(k for k, r in hw.items() if r["prf"]), set())
        self.assertEqual([r["arch"] for k, r in refs.items() if k in ("ci1", "cz1")],
                         ["rv32i", "rv32i_zmmul"])

    def test_worked_answers(self):
        data = cm.read()
        refs, hw, models = cm.validate(data)
        gu, cu = hw["gzu"], hw["czu"]
        self.assertEqual((cu["retired"]-gu["retired"], cu["cycles"]-gu["cycles"]),
                         (4220685, 7066241))
        self.assertEqual((refs["gzu"]["retired"]-gu["retired"], gu["total"]-gu["cycles"]),
                         (12562, 30167))
        self.assertEqual(gu["cycles"]-gu["idle0"], 64718961)
        self.assertEqual(gu["memEnd"]-gu["partialMem"], 12024)
        self.assertEqual(gu["retired"]*5//12, 11605557)
        self.assertEqual(models["gzu"]["chain"], 20774805)
        self.assertEqual((hw["ci3"]["mulEntries"], hw["ci3"]["mulWords"], hw["ci3"]["mulControls"]),
                         (946800, 51157600, 8660800))
        self.assertEqual(hw["cz3"]["products"], hw["ci3"]["mulEntries"])
        self.assertEqual(models["czu"]["p4Store"]-models["czu"]["p6Store"], 114853)
        self.assertEqual(models["czu"]["probe4"]-models["czu"]["probe6"], 1008590)
        self.assertEqual(int(hw["ci3"]["cycles"]*data["ps"]["tag"]/data["ps"]["scout"]), 88291116)
        self.assertTrue(all(r["retired"] < 2*r["cycles"] for r in hw.values()))
        z = [m for k, m in models.items() if not k.startswith("ci")]
        self.assertTrue(all(m["roi"] < 2*m["chain"] and m["roi"] < 2*m["both2"] for m in z))
        self.assertEqual([m["key"] for m in z if m["roi"] >= 2.4*m["fast"]], ["cz1"])

    def test_bad_records(self):
        for table, idx, field in [
            ("references", 0, "seedcrc"), ("references", 8, "crcfinal"),
            ("observed", 0, "begin"), ("observed", 7, "trace"), ("observed", 6, "image"),
            ("observed", 0, "idle3"), ("observed", 3, "issue4"), ("observed", 5, "retire1"),
            ("schedules", 0, "roi"), ("schedules", 1, "headAlu2"), ("schedules", 3, "p4Read"),
        ]:
            with self.subTest(field=field):
                data = cm.read()
                row = data[table][idx]
                row[field] = "a"*64 if isinstance(row[field], str) else row[field]+1
                with self.assertRaises(ValueError):
                    cm.validate(data)
