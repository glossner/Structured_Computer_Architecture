"""Reconcile one dependent load per link with the retry and tag counters."""
import csv
import hashlib
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory

from check_terrace import boot

HOME = Path(__file__).resolve().parents[1] / "terrace"

# Byte-identical results of a second run of the Chisel/Verilator probes.
REPLAY = {
    "chase": (7, "261cc7bd309dc99820543203baea85f5a37d23e5e7b7e335ccfd88db53e10866"),
    "streams": (48, "3602e8972700f2cda504cb86acec53eb455c6e58cb92f04927fac4b35a16875b"),
    "probes": (10, "2955ec9cd84465403a0ff442dfde8bc1705bf81ad4e935d32ec7361b9be7e84f"),
    "stride": (12, "41a02cb798cc19a2e04e6b2868538bd0812f9172a304a4d34dbeb0f5c77cbb03"),
    "walk": (88, "5e19a3b5e228ce19f840c06688308f2609b606f6cc082b0977f330825ae7616c"),
}


class BankReplay(unittest.TestCase):
    def test_user_work_after_boot(self):
        from check_terrace import linux, read
        original = read(HOME / "linux.csv")
        receipts = read(Path(__file__).with_name("terrace_linux.csv"))
        results = linux(original, receipts)
        for case, count, delta in (("gzu", 34359338, 1814473),
                                  ("gzu-validation", 34352963, 1720357)):
            cached, direct = (results[case, mode] for mode in ("cached", "direct"))
            self.assertEqual((cached["hart"], direct["hart"]), ("1", "0"))
            self.assertEqual({int(r["timed"]) for r in (cached, direct)}, {count})
            self.assertEqual(int(cached["clocks"]) - int(direct["clocks"]), delta)
            self.assertEqual(cached["elf"], direct["elf"])
        for field in ("first", "stop", "hart", "seed", "dtb", "final", "ptw", "roi_peer"):
            trial = [dict(r) for r in original]
            trial[0][field] = "123"
            with self.subTest(field=field), self.assertRaises(ValueError):
                linux(trial, receipts)

    def test_same_tables(self):
        for name, (size, digest) in REPLAY.items():
            with self.subTest(table=name):
                payload = (HOME / (name + ".csv")).read_bytes()
                self.assertEqual(hashlib.sha256(payload).hexdigest(), digest)
                self.assertEqual(len(list(csv.DictReader(payload.decode().splitlines()))), size)

    def test_dirty_list_capacity(self):
        with (HOME / "chase.csv").open() as f:
            rows = {int(r["kib"]): r for r in csv.DictReader(f)}
        self.assertEqual(set(rows), {32, 96, 128, 512, 3072, 6144, 8192})
        for size in (3072, 6144, 8192):
            r = rows[size]
            nodes = size * 1024 // 64
            rereads = int(r["ramRead"]) - int(r["iAlloc"]) - nodes
            self.assertEqual(int(r["iAlloc"]), 2)
            self.assertEqual(nodes - int(r["l3Hit"]), rereads)
            self.assertEqual(int(r["ramWrite"]), rereads)
        self.assertEqual([int(rows[k]["ramWrite"]) for k in (3072, 6144, 8192)],
                         [0, 15, 131072])

    def test_ports_against_the_cycle_budget(self):
        with (HOME / "streams.csv").open() as f:
            rows = list(csv.DictReader(f))
        cases = {r["case"] for r in rows}
        self.assertEqual(len(cases), 8)
        samples = {(r["core"], r["case"], int(r["wait"])): r for r in rows}
        self.assertEqual(set(samples), {(core, case, wait) for case in cases
                                      for core in ("4", "8", "pair") for wait in (0, 5)})
        for r in rows:
            counts = list(map(int, r["hist"].split()))
            self.assertEqual(len(counts), 15)
            self.assertEqual(sum(counts), int(r["clocks"]))
            self.assertEqual(samples["4", r["case"], 0]["matched"], r["matched"])
        for wait, first, second, full in [(0, 4830, 2789, 2035), (5, 25409, 25251, 0)]:
            narrow = samples["4", "ports", wait]
            wide = samples["8", "ports", wait]
            self.assertEqual(int(wide["matched"]), 12566)
            self.assertEqual((int(narrow["clocks"]), int(wide["clocks"])), (first, second))
            self.assertEqual(int(wide["hist"].split()[-1]), full)

    def test_same_boot_with_a_new_host_executable(self):
        source = HOME / "boot.csv"
        with source.open() as f:
            original, = csv.DictReader(f)
        self.assertEqual(original["cycles"], "170002074")
        with TemporaryDirectory() as d:
            other = Path(d) / "measured.csv"
            text = source.read_text().replace(original["sim"], "ab" * 32)
            other.write_text(text)
            self.assertEqual(len(boot(source, other)), 44)
            other.write_text(text.replace("170002074", "170002075"))
            with self.assertRaises(ValueError):
                boot(source, other)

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


class BareTests(unittest.TestCase):
    def setUp(self):
        import check_terrace as ct
        self.check = ct.bare
        self.rows = ct.read(ct.ORIGINAL / "bare.csv")
        self.edges = ct.read(Path(__file__).with_name("terrace_bare.csv"))

    def test_both_inputs_at_every_setting(self):
        cases = self.check(self.rows, self.edges)
        self.assertEqual(len(cases), 10)
        self.assertEqual(sum(int(r["dAccept"]) for r in self.edges), 4)
        self.assertEqual(sum(int(r["iLookup"]) for r in self.edges), 12)

    def test_wrong_stop_edge(self):
        self.edges[0]["dLookup"] = "0"
        with self.assertRaisesRegex(ValueError, "post-stop probes"):
            self.check(self.rows, self.edges)

    def test_wrong_counter_even_when_time_matches(self):
        self.rows[0]["iHit"] = self.rows[0]["iLookup"]
        with self.assertRaisesRegex(ValueError, "bare timer or collector"):
            self.check(self.rows, self.edges)


if __name__ == "__main__":
    unittest.main()
