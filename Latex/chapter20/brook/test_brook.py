from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from brook.report import ROOT, evidence, load, verify


class TestBrook(unittest.TestCase):
    def setUp(self):
        self.args = [load(ROOT / (key + '.csv')) for key in ('probes','graph','guards')]

    def test_balances_and_table(self):
        verify()

    def test_reject_changes(self):
        for file, row, key in [(0,2,'graph_offers'), (0,7,'graph_late'), (1,4,'first'),
                               (1,8,'events'), (1,3,'parents'), (2,5,'trained')]:
            with self.subTest(field=key):
                target = self.args[file][row]
                value = target[key]
                target[key] = '1' if value != '1' else '0'
                with self.assertRaises(ValueError):
                    evidence(*self.args)
                target[key] = value

    def test_cross_scope_substitution(self):
        r = self.args[1][10]
        r['cycles'] = r['whole']
        with self.assertRaises(ValueError):
            evidence(*self.args)


if __name__ == '__main__':
    unittest.main()
