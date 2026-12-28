"""Check the single-hart tables and worked answers."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from guests import report as s, steps


class Suite(unittest.TestCase):
    def setUp(self):
        self.src = s.images()
        self.raw = s.table(s.HERE/'whole.csv')

    def test_long_controls(self):
        data = steps.verify()
        self.assertEqual(len(data), 17)
        self.assertEqual(data['Rapids10'], data['Harbor10'])
        self.assertEqual(data['Harbor10'], data['Cairn10 First'])
        self.assertEqual(data['Cairn10 Miss']['gzu'], 5645862)

    def test_panel(self):
        data = s.verify()
        for p in [0, 1]:
            row = s.stats(data, p)
            self.assertEqual(row['retired'], 54836398)
            self.assertAlmostEqual(row['cycles']*row['ipc'], row['retired'])

    def reject(self, why):
        with self.assertRaisesRegex(ValueError, why):
            s.validate(self.raw, self.src)

    def test_effect_by_guest(self):
        data = s.verify()
        delta = {k: data[k, 0]['cycles'] - data[k, 1]['cycles'] for k in self.src}
        self.assertEqual((sum(d > 0 for d in delta.values()), sum(d == 0 for d in delta.values()),
                          sum(d < 0 for d in delta.values())), (14, 4, 4))
        self.assertEqual(sum(delta.values()), 231680)
        self.assertEqual(sum(x for x in delta.values() if x < 0), -8401)
        self.assertEqual(sorted(delta, key=delta.get)[-3:], ['cubic', 'slre', 'matmult-int'])
        self.assertEqual(sum(sorted(delta.values())[-3:]), 172941)
        for p, expected in enumerate([(11117056, 4.9326, 3.8732), (10885376, 5.0376, 3.9581)]):
            row = s.stats(data, p)
            self.assertEqual((row['cycles'], round(row['ipc'], 4), round(row['gm'], 4)), expected)

    def test_matrix_grants(self):
        data = s.verify()
        a, b = [data['matmult-int', p] for p in (0, 1)]
        self.assertEqual((a['retired'], a['cycles'], b['cycles']), (4748667, 767438, 678871))
        self.assertEqual((a['issue'], b['issue']), (5667678, 5530611))
        self.assertEqual((a['wrong'], b['wrong'], b['changed']), (19980, 1189, 527))
        self.assertEqual((a['grantTen'], b['grantTen']), (3854, 141250))
        self.assertEqual((a['retireZero'], b['retireZero']), (137012, 54989))
        self.assertEqual(a['cycles'] - b['cycles'] - (a['retireZero'] - b['retireZero']), 6544)
        self.assertEqual([round(r['live_sum'] / r['cycles'], 2) for r in (a, b)], [103.32, 151.68])

    def test_huffbench_regression(self):
        data = s.verify()
        a, b = [data['huffbench', p] for p in (0,1)]
        self.assertEqual((a['retired'], a['cycles'], b['cycles']), (3195681, 595596, 601041))
        self.assertEqual(a['wrong'] - b['wrong'], 681)
        self.assertEqual(a['redirects'] - b['redirects'], 306)
        self.assertEqual(b['issue'] - a['issue'], 24935)
        self.assertEqual(b['retries'] - a['retries'], 5012)
        self.assertEqual((a['retireZero'], b['retireZero']), (56428, 58766))
        self.assertEqual(b['retireEmptySlots'] - a['retireEmptySlots'], 23380)
        self.assertEqual(b['retirePartialSlots'] - a['retirePartialSlots'], 31070)

    def test_wrong_elf(self):
        self.raw[1]['image'] = self.raw[2]['image']
        self.reject('stream')

    def test_wrong_reference(self):
        self.raw[-1]['reference'] = self.raw[0]['reference']
        self.reject('stream')

    def test_lost_grant(self):
        self.raw[0]['grantEmptySlots'] = '1'
        self.reject('slot identity')

    def test_wrong_count(self):
        self.raw[0]['selectedWrong'] = str(1+int(self.raw[0]['selectedWrong']))
        self.reject('priority')

    def test_occupancy(self):
        self.raw[0]['live_peak'] = '161'
        self.reject('occupancy')

    def test_missing(self):
        self.raw.pop()
        self.reject('incomplete')

    def test_duplicate(self):
        self.raw.append(self.raw[1])
        self.reject('duplicate')

    def test_same_controls(self):
        self.raw[1]['taken'] = str(max(0, int(self.raw[1]['taken']) - 1))
        self.reject('same conditional stream')
