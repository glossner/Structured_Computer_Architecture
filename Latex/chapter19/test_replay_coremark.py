"""A whole-run count, reversed seed or different observer must not enter the timed interval."""
import copy
from decimal import Decimal as D
import json
import unittest

from replay_coremark import checked
from replay_tables import BASE, rows


class HundredTests(unittest.TestCase):
    def setUp(self):
        self.receipt = json.loads((BASE / "replay/first100.json").read_bytes())
        self.images = rows(BASE / "coremark/observed.csv")
        self.refs = rows(BASE / "coremark/references.csv")
        self.designs = json.loads((BASE / "records.json").read_bytes())["designs"]

    def check(self):
        return {r["key"]: r for r in checked(self.receipt, self.images, self.refs, self.designs)}

    def test_timed_clock_budget(self):
        times = self.check()
        self.assertEqual(len(times), 10)
        t, s = times["ci3"], times["scout"]
        limit = t["repeat_ms"] * 10**9 / s["cycles"]
        self.assertEqual(round(limit, 2), D("779.29"))
        self.assertGreater(s["repeat_ps"], limit)
        self.assertEqual(t["retired"], s["retired"])
        self.assertTrue(all(t["repeat_ps"] == t["all_ps"] for t in times.values()))
        self.assertEqual(times["gzu"]["repeat_ms"], D("49.739719542876"))
        self.assertNotEqual(times["gzu-validation"]["retired"], times["gzu"]["retired"])

    def test_substituted_run(self):
        original = copy.deepcopy(self.images)
        for field in ("image", "trace", "cycles", "retired", "begin", "issue4", "redirects"):
            with self.subTest(field=field):
                self.images = copy.deepcopy(original)
                self.images[0][field] = self.images[3][field]
                with self.assertRaises(ValueError):
                    self.check()

    def test_incomplete_set(self):
        self.images.pop()
        with self.assertRaisesRegex(ValueError, "CoreMark inputs"):
            self.check()

    def test_wrong_hardware(self):
        self.receipt["points"]["tag"]["normalized"] = self.receipt["points"]["scout"]["normalized"]
        with self.assertRaisesRegex(ValueError, "CoreMark hardware"):
            self.check()
