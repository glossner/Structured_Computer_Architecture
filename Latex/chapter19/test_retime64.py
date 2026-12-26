"""Audit the path rebuild, controlled schedules and worked examples."""
from decimal import Decimal as D
import unittest

import packed64_tables as packed
import retime64_tables as study
from lsu_tables import index


class TimingTests(unittest.TestCase):
    def test_source_and_schedule(self):
        d = study.read()
        study.check(d)
        paths = index(d["arcs"], "core", "step")
        self.assertEqual(paths["span64","164"]["net"], "shiftAmount_12[3]")
        self.assertEqual(paths["arc64","95"]["net"], "selected_3_fetch_word_inst[27]")
        groups = index(d["families"],"core","group")
        self.assertEqual(D(groups["span64","rename"]["period_ps"]), D("2968.6776"))
        self.assertEqual(D(groups["arc64","wake"]["buffers_ps"]), D("1107.8648"))

    def test_break_even(self):
        d = study.read()
        _, times = packed.execution_times(d, study.CORES)
        base = times["pivot64","gzu"]["estimated_ms"]*D(1e9)
        for c,tie in (("span64","2054.97"),("arc64","1856.43")):
            a = times[c,"gzu"]
            self.assertEqual(round(base/a["cycles"],2), D(tie))
        self.assertEqual(round(base*D("2.4")/D(27853338)/1000,3), D("1.880"))
        self.assertGreater(times["arc64","gzu"]["cycles"],times["span64","gzu"]["cycles"])
        self.assertLess(times["arc64","gzu"]["estimated_ms"],times["span64","gzu"]["estimated_ms"])

    def test_filters(self):
        d = study.read()
        p = index(d["ports"],"core","opt")
        a,b = p["arc64","o3"],p["bay64","o3"]
        self.assertEqual(int(b["clocks"])-int(a["clocks"]),2506)
        self.assertEqual((a["ordered_reads"],b["ordered_reads"]),("46","345"))

    def test_tentative_counts(self):
        r = index(study.read()["observed"],"core","key")
        a,b = (r[c,"gzu"] for c in ("arc64","quay64"))
        self.assertEqual(int(b["ready"])-int(a["ready"]),146479)
        self.assertEqual(int(b["contention"])-int(a["contention"]),25123)
        self.assertEqual(int(a["grants"]),30549378)
        self.assertEqual(a["grants"],b["grants"])
        self.assertEqual(int(b["retire0"])-int(r["span64","gzu"]["retire0"]),1095128)

    def test_invalid_evidence(self):
        d = study.read()
        for name,key,value in (
            ("observed","trace","different"), ("observed","cycles","10"),
            ("timing","overall","0"), ("manifest","stageWrites","0"),
            ("regeneration","current","mismatched"), ("schedules","sha256",""),
            ("arcs","arrival_ps","123456"), ("arcs","sink","wrong"),
            ("families","count","0"), ("families","period_ps","0"),
            ("fir","verified_outputs","100"), ("products","trace_sha256","changed")):
            with self.subTest(name=name,key=key):
                row = d[name][0]
                old = row[key]
                row[key] = value
                with self.assertRaises(ValueError):
                    study.check(d)
                row[key] = old
