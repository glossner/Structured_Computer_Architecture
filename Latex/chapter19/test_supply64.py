"""A missing slot or a changed binary must invalidate the teaching panels."""
from copy import deepcopy
import unittest
import supply64_tables as supply


class TestSupply(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = supply.read()

    def test_reference(self):
        supply.check(self.data)

    def test_reject_unbalanced_boundary(self):
        for field in ("frontRob","waitIssue","retirePending"):
            d = deepcopy(self.data)
            r = d["observed"][0]
            r[field] = str(int(r[field])+1)
            with self.subTest(field=field), self.assertRaises(ValueError):
                supply.check(d)

    def test_changed_stream(self):
        d = deepcopy(self.data)
        d["observed"][0]["trace"] = "0"*64
        with self.assertRaises(ValueError):
            supply.check(d)
