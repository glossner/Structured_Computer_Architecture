"""Reconcile one dependent load per link with the retry and tag counters."""
import csv
import hashlib
from pathlib import Path
import unittest

HOME = Path(__file__).resolve().parents[1] / "terrace"

# Byte-identical results of a second run of the Chisel/Verilator probes.
REPLAY = {
    "probes": (10, "2955ec9cd84465403a0ff442dfde8bc1705bf81ad4e935d32ec7361b9be7e84f"),
    "stride": (12, "41a02cb798cc19a2e04e6b2868538bd0812f9172a304a4d34dbeb0f5c77cbb03"),
    "walk": (88, "5e19a3b5e228ce19f840c06688308f2609b606f6cc082b0977f330825ae7616c"),
}


class BankReplay(unittest.TestCase):
    def test_same_tables(self):
        for name, (size, digest) in REPLAY.items():
            with self.subTest(table=name):
                payload = (HOME / (name + ".csv")).read_bytes()
                self.assertEqual(hashlib.sha256(payload).hexdigest(), digest)
                self.assertEqual(len(list(csv.DictReader(payload.decode().splitlines()))), size)

    def test_one_dependent_request(self):
        seen = set()
        with (HOME / "walk.csv").open() as f:
            for row in csv.DictReader(f):
                key = row["shape"], row["option"], row["kib"], row["pass"]
                self.assertNotIn(key, seen)
                seen.add(key)
                loads = int(row["nodes"])
                self.assertEqual(loads * int(row["line"]), 1024 * int(row["kib"]))
                self.assertEqual(int(row["clocks"]), loads + int(row["retries"]), key)
                self.assertEqual(int(row["l1"]), loads * int(row["hit"]), key)
        self.assertEqual(len(seen), 88)
        self.assertEqual(len({k[:3] for k in seen}), 44)
        self.assertEqual({k[-1] for k in seen}, {"0", "1"})

    def test_pin_delay_example(self):
        with (HOME / "walk.csv").open() as f:
            values = {
                row["option"]: tuple(int(row[k]) for k in ("nodes", "l1", "l2", "retries", "clocks"))
                for row in csv.DictReader(f)
                if (row["shape"], row["kib"], row["pass"]) == ("terrace", "128", "1")
            }
        self.assertEqual(values["base"], (2048, 2048, 2048, 18432, 20480))
        self.assertEqual(values["TERRACE_L1=3"], (2048, 6144, 2048, 22528, 24576))


if __name__ == "__main__":
    unittest.main()
