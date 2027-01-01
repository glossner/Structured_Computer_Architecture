"""Recover each simulator invocation's CSV from the published result keys."""
import csv
import hashlib
import io
from pathlib import Path
import unittest


LEDGER = Path(__file__).resolve().parents[1] / "litmus.csv"
FIRST = ["spike", "Protected", "Spatial", "Twin", "GuardedTwin"]
PAIR = ["spike", "ReadPairTwin"]


def receipt(rows, engines):
    """The driver sorts by input filename, then follows command line order."""
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    def key(row):
        return (row["test"] + ".litmus", engines.index(row["implementation"]),
                int(row["wait_bound"]))

    subset = [r for r in rows if r["implementation"] in engines]
    for row in sorted(subset, key=key):
        if row["implementation"] == "ReadPairTwin":
            row = dict(row, implementation="read-pair-twin-1")
        writer.writerow(row)
    return len(subset), hashlib.sha256(out.getvalue().encode()).hexdigest()


class OrderingReplay(unittest.TestCase):
    def setUp(self):
        with LEDGER.open(newline="") as f:
            self.rows = list(csv.DictReader(f))

    def test_two_hardware_runs_share_the_spike_reference(self):
        self.assertEqual(receipt(self.rows, FIRST), (
            612, "06de027102e9a3837bf8b0821e7fe2b1740c6fcaeb74d3130cefff5bdddf75c9"))
        self.assertEqual(receipt(self.rows, PAIR), (
            180, "40eedf2713dd21d9112fda13992de52913172ee43351eb7d60e92ff82c91f213"))
        self.assertEqual(sum(r["implementation"] == "spike" for r in self.rows), 36)
        self.assertEqual(len(self.rows), 612 + 180 - 36)

    def test_store_buffer_example(self):
        sb = {r["implementation"]: r for r in self.rows
              if r["test"] == "SB" and r["wait_bound"] == "0"}
        self.assertEqual(sb["Protected"]["observed"], "0:x7=1 1:x7=1")
        self.assertEqual(sb["spike"]["observed"], "0:x7=0 1:x7=1")
        self.assertEqual({int(r["herd_states"]) for r in sb.values()}, {4})
        hardware = {(r["test"], r["observed"]) for r in self.rows
                    if r["implementation"] != "spike"}
        self.assertEqual(len(hardware), 70)
