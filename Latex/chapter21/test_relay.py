import unittest

import relay
import report


class TwoFactors(unittest.TestCase):
    def test_interaction(self):
        rows = relay.matched(relay.data("groups"), relay.data("threads"))
        off, value, name, both = [r[0] for r in rows]
        self.assertEqual((value - off, name - off, both - off), (49571, -571, 52673))
        self.assertEqual((both - value, both - value - (name - off)), (3102, 3673))
        self.assertEqual(relay.render(rows), (relay.HERE / "modes.tex").read_text())

    def test_quiet_control(self):
        t = relay.data("threads")
        relay.group(t)[0]["vp"] = "1"
        with self.assertRaisesRegex(ValueError, "hart counters"):
            relay.matched(relay.data("groups"), t)

    def test_distinct_guests(self):
        rows = relay.data("groups")
        relay.group(rows)[1]["image"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "different guest"):
            relay.matched(rows, relay.data("threads"))

    def test_seed(self):
        rows = relay.data("threads")
        relay.group(rows)[1]["case"] = "gzu-validation"
        with self.assertRaisesRegex(ValueError, "four distinct"):
            relay.matched(relay.data("groups"), rows)

    def test_outcomes(self):
        pairs = report.validate(report.read((report.ROOT / "runs.csv").read_text()))
        for a, b in pairs:
            self.assertEqual(b["wrongV"], b["replay"])
        faster = [a["name"] for a, b in pairs if b["clocks"] < a["clocks"]]
        slower = [a["name"] for a, b in pairs if b["clocks"] > a["clocks"]]
        self.assertEqual(faster, ["ring-8"])
        self.assertEqual(slower, ["bfs-256", "bfs-2048", "SSSP-256", "SSSP-2048"])
        equal = [(a, b) for a, b in pairs if b["clocks"] == a["clocks"]]
        self.assertEqual(len(equal), 5)
        for a, b in equal:
            self.assertEqual(b["vp"], 0)
            self.assertEqual(a["trace"], b["trace"])
