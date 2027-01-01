import json
import unittest
import compare_tools as ct


class Replay(unittest.TestCase):
    def setUp(self):
        self.guests = ct.by(ct.read(ct.HERE / "guests.csv"), "program")
        self.checks = ct.by(ct.read(ct.HERE / "checks.csv"), "name")

    def test_public_tables(self):
        for file, content in ct.generate().items():
            self.assertEqual(content, (ct.HERE / file).read_text())

    def test_second_port_accepts_and_clock_savings(self):
        receipts = ct.by(ct.read(ct.HERE / "cache_guests.csv"), "name")
        obs = ct.read(ct.HERE / "observer.csv")
        runs = ct.read(ct.BASE / "runs.csv")
        changes = ct.cache_comparison(receipts, obs, self.guests, runs)
        self.assertEqual(changes["matmult-int"], (44227, 44227))
        self.assertEqual(changes["wikisort"], (49246, 1209))
        self.assertEqual(sum(n > 0 for _, n in changes.values()), 15)
        self.assertEqual(sum(n == 0 for _, n in changes.values()), 7)
        self.assertEqual(tuple(map(sum, zip(*changes.values()))), (594322, 304854))
        for key, message in (("sim", "simulator"), ("beat_clocks", "setup"),
                             ("runs_sha256", "counters")):
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, message):
                trial = {k: dict(v) for k, v in receipts.items()}
                trial["ReadPair"][key] = "0"
                ct.cache_comparison(trial, obs, self.guests, runs)
        next(r for r in runs if r["name"] == "ReadPair")["secondaryHits"] = "123"
        with self.assertRaisesRegex(ValueError, "counters"):
            ct.cache_comparison(receipts, obs, self.guests, runs)

    def test_boot_counters_match_within_each_image(self):
        receipts = ct.by(ct.read(ct.HERE / "platform.csv"), "machine")
        systems = ct.by(ct.read(ct.BASE / "systems.csv"), "machine")
        self.assertEqual(systems.keys(), {"Control", "Spatial", "Protected", "GuardedTwin"})
        self.assertEqual(receipts.keys(), systems.keys())
        for label, row in systems.items():
            receipt = receipts[label]
            source = self.checks["Control"]["revision"] if label == "Control" else row["hardware"]
            self.assertEqual(receipt["generator"], source)
            self.assertEqual(row["tick"], "4")
            self.assertEqual(ct.sha256(ct.csv_text([row]).encode()).hexdigest(),
                             receipt["row_sha256"])
        for key in ("rtl_manifest", "simulator", "uart", "harts"):
            ids = {r[key] for r in receipts.values()}
            self.assertEqual(len(ids), 4)
            for d in ids:
                self.assertRegex(d, r"^[a-f0-9]{64}$")
        self.assertEqual(receipts["Control"]["rtl_manifest"], self.checks["Control"]["rtl_sha256"])
        for first, second in [("Control", "Spatial"), ("Protected", "GuardedTwin")]:
            for key in ("firmware_sha256", "kernel_sha256", "dtb_sha256", "initrd_sha256"):
                self.assertEqual(systems[first][key], systems[second][key])
        guard = systems["GuardedTwin"]
        self.assertEqual((guard["eight_issue"], guard["fast_fp"]), ("6954", "0"))

    def test_repeat_whole_core_budgets(self):
        rows, times = ct.comparison(self.checks, self.guests)
        self.assertEqual(len(times), 11 * 22)
        table = ct.system_rows(rows).splitlines()
        self.assertEqual(table[1], r"\newcommand{\SummitReplaySystemRows}{%")
        self.assertEqual(table[-1], "}")
        self.assertEqual(sum(line.endswith(r"\\") for line in table), 11)
        with self.assertRaisesRegex(ValueError, "coverage"):
            ct.system_rows(rows[:-1])
        points = ct.by(rows, "name")
        paired, split, flight, guarded = [points[k] for k in ("Paired", "Split", "Flight", "Guarded")]
        limit = paired["replay_ms"] * 10**9 / split["cycles"]
        self.assertEqual(round(limit, 2), ct.D("6252.73"))
        self.assertEqual(round(limit - split["replay_ps"], 2), ct.D("15.96"))
        self.assertEqual(round(paired["replay_ms"] - split["replay_ms"], 3), ct.D("0.717"))
        self.assertEqual(round(guarded["replay_ms"] / flight["replay_ms"], 3), ct.D("1.351"))
        self.assertEqual(round(guarded["replay_all_ms"] / flight["replay_all_ms"], 3),
                         ct.D("1.060"))
        groups = {k: ct.by([t for t in times if t["name"] == k], "program") for k in points}
        a, b = groups["Paired"], groups["Split"]
        self.assertTrue(all(a[k]["cycles"] < b[k]["cycles"] for k in a))
        for field, count in (("prior_us", 20), ("replay_us", 15), ("replay_all_us", 17)):
            self.assertEqual(sum(b[k][field] < a[k][field] for k in a), count)
        self.assertEqual(round(b["cubic"]["replay_us"] - a["cubic"]["replay_us"], 2),
                         ct.D("1978.57"))
        self.assertTrue(all(groups["Guarded"][k]["cycles"] == groups["Flight"][k]["cycles"]
                            for k in a))

    def test_fetch_timing_boundaries(self):
        summary, _ = ct.comparison(self.checks, self.guests)
        result = {row["name"]: row for row in summary}
        one, two = (result[k] for k in ("Flight", "Paired"))
        self.assertEqual(int(one["cycles"]) - int(two["cycles"]), 123792)
        self.assertEqual(one["retired"], two["retired"])
        self.assertLess(one["replay_ms"], one["prior_ms"])
        self.assertGreater(one["replay_all_ms"], one["prior_all_ms"])
        for boundary in ("prior", "replay", "prior_all", "replay_all"):
            self.assertLess(one[boundary + "_ms"], two[boundary + "_ms"])
        for k in ("Flight", "Paired"):
            self.assertEqual(json.loads(self.checks[k]["all_path"]),
                             ["wide_fetch_bits[1]", "engine.BlockSupply.pc[63]"])

    def test_per_program_window_cycles(self):
        results, _ = ct.comparison(self.checks, self.guests)
        jobs = ct.read(ct.BASE / "runs.csv")
        pair = [r for r in jobs if r["name"] == "W320"]
        for item, delta in zip(pair, (1, -1)):
            item["cycles"] = str(int(item["cycles"]) + delta)
        with self.assertRaisesRegex(ValueError, "Window program cycles"):
            ct.windows(results, jobs)

    def test_clock_order_changes_without_an_ipc_gain(self):
        results, _ = ct.comparison(self.checks, self.guests)
        windows = {x["name"]: x for x in results if x["name"].startswith("W")}
        small, large = windows["W160"], windows["W640"]
        self.assertEqual({int(x["cycles"]) for x in windows.values()}, {43319944})
        self.assertLess(small["prior_ms"], large["prior_ms"])
        self.assertEqual(round(small["replay_ms"] - large["replay_ms"], 3), ct.D("0.755"))
        self.assertEqual(round(ct.D(large["replay_um2"]) / ct.D(small["replay_um2"]), 2),
                         ct.D("2.21"))

    def test_unmatched_window_boundary(self):
        results, _ = ct.comparison(self.checks, self.guests)
        next(r for r in results if r["name"] == "W160")["replay_all_ps"] += 1
        with self.assertRaisesRegex(ValueError, "Interface limits"):
            ct.windows(results, ct.read(ct.BASE / "runs.csv"))

    def test_fp_paths_and_nbody(self):
        aggregate, times = ct.comparison(self.checks, self.guests)
        programs = {(r["name"], r["program"]): r for r in times}
        changes = {n for n in self.guests if
                   programs["W320", n]["cycles"] != programs["Six", n]["cycles"]}
        self.assertEqual(changes, {"cubic", "minver", "nbody", "st", "wikisort"})
        base, six = (programs[k, "nbody"] for k in ("W320", "Six"))
        self.assertEqual(int(six["cycles"]) - int(base["cycles"]), 16790)
        self.assertEqual([f"{x['replay_all_us']/1000:.3f}" for x in (base, six)],
                         ["5.287", "3.086"])
        ledger = ct.read(ct.BASE / "runs.csv")
        row, = [r for r in ledger if (r["name"], r["program"]) == ("Six", "nbody")]
        hist = list(map(int, row["floating_hist"].split()))
        self.assertEqual(hist[:2], [675250, 22297])
        self.assertEqual(sum(hist[2:]), 0)
        for group in aggregate:
            if group["name"] in ("W320", "Six"):
                target = {"W320": "336.43", "Six": "191.46"}[group["name"]]
                self.assertEqual(group["replay_all_ps"], group["replay_ps"])
                self.assertEqual(f"{group['replay_all_ms']:.2f}", target)

    def test_boundaries(self):
        aggregate, times = ct.comparison(self.checks, self.guests)
        for design in aggregate:
            programs = [r for r in times if r["name"] == design["name"]]
            self.assertEqual(len(programs), 22)
            for label in ("prior", "replay", "prior_all", "replay_all"):
                self.assertEqual(sum(p[label + "_us"] for p in programs),
                                 design[label + "_ms"] * 1000)
        self.assertEqual(self.guests["coremark"]["retired"], "405020")

    def test_stale_reference(self):
        self.guests["st"]["reference"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "Spike log"):
            ct.comparison(self.checks, self.guests)

    def test_old_coremark(self):
        self.guests["coremark"]["retired"] = "403643"
        with self.assertRaisesRegex(ValueError, "coremark"):
            ct.comparison(self.checks, self.guests)

    def test_counter_drift(self):
        self.checks["Control"]["runs_sha256"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "counters"):
            ct.comparison(self.checks, self.guests)

    def test_missing_wait(self):
        self.checks["Control"]["signatures"] = "159"
        with self.assertRaisesRegex(ValueError, "wait settings"):
            ct.comparison(self.checks, self.guests)

    def test_hidden_bank_delay(self):
        rows = ct.read(ct.HERE / "observer.csv")
        rows[1].update(delay0="159", delay1="0", delay2="0", delay3="0", delay4="0")
        with self.assertRaisesRegex(ValueError, "Bank drain"):
            ct.observer(rows, self.checks["Control"])

    def test_missing_is_not_zero(self):
        rows = ct.read(ct.HERE / "observer.csv")
        rows[-1]["loop_only"] = "0"
        with self.assertRaisesRegex(ValueError, "exit comparison"):
            ct.observer(rows, self.checks["Control"])

    def test_illegal_interface(self):
        self.checks["Control"]["interface_ps"] = "99999"
        with self.assertRaisesRegex(ValueError, "Unrestricted"):
            ct.comparison(self.checks, self.guests)

    def test_combinational_block(self):
        blocks = ct.by(ct.read(ct.HERE / "units.csv"), "name")
        blocks["IntegerLane"]["r2r_ps"] = "500"
        with self.assertRaisesRegex(ValueError, "register boundary"):
            ct.units(blocks)

    def test_conflicting_boundaries(self):
        blocks = ct.by(ct.read(ct.HERE / "units.csv"), "name")
        old = ct.by(ct.read(ct.BASE / "units.csv"), "name")
        self.assertGreater(ct.D(blocks["FloatingLane"]["r2r_ps"]),
                           ct.D(old["FloatingLane"]["r2r_ps"]))
        self.assertLess(ct.D(blocks["FloatingLane"]["all_ps"]),
                        ct.D(old["FloatingLane"]["all_ps"]))
