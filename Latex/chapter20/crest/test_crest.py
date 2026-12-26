"""Negative tests for boundaries that can otherwise inflate measured IPC."""
from copy import deepcopy
import unittest
import report


class TestCrest(unittest.TestCase):
    def setUp(self):
        self.records = [report.read(k) for k in ("direct", "slots", "spatial")]

    def reject(self, table, row, key, value):
        mutated = deepcopy(self.records)
        mutated[table][row][key] = value
        with self.assertRaises(ValueError):
            report.render(*mutated)

    def test_original(self):
        self.assertEqual(report.render(*self.records), (report.ROOT/"panels.tex").read_text())

    def test_timer_and_reference(self):
        self.reject(0, 0, "clocks", str(int(self.records[0][0]["clocks"])-1))
        self.reject(0, 5, "image", self.records[0][4]["image"])
        self.reject(0, 2, "end", str(int(self.records[0][2]["end"])+1))

    def test_each_budget(self):
        for field in ("supply", "limited"):
            self.reject(1, 0, field, str(int(self.records[1][0][field])+1))
        loss = report.vector(self.records[1][0], "retireLoss")
        loss[-1] += 1
        self.reject(1, 0, "retireLoss", " ".join(map(str,loss)))

    def test_interrupt_prefix(self):
        events = report.read("interrupt")
        report.timer(events)
        events[-2]["pc"] = "80000788"
        with self.assertRaises(ValueError):
            report.timer(events)

    def test_spatial_totals(self):
        self.reject(2, 1, "mixed", "0")
        self.reject(2, 2, "makespan", str(int(self.records[2][2]["makespan"])-1))
        self.reject(2, 2, "image", self.records[2][0]["image"])
        self.reject(2, 1, "peakLoads", "5")
