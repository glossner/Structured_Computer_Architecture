import importlib.util
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('training_evidence', HERE / 'report.py')
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


class Training(unittest.TestCase):
    def setUp(self):
        self.rows = list(map(r.integer, r.table(HERE / 'grants.csv')))
        self.inputs = r.table(HERE.parent / 'fjord/manifest.csv')
        self.graph = r.table(HERE.parent / 'suite/direction.csv')

    def reject(self, bad):
        with self.assertRaises(ValueError):
            r.crosscheck(bad, self.inputs, self.graph)

    def test_all(self):
        self.assertEqual(len(r.verify()), 12)

    def test_duplicate(self):
        self.reject(self.rows[:-1] + [self.rows[0]])

    def test_different_stream(self):
        self.rows[0]['spike'] = '0' * 64
        self.reject(self.rows)

    def test_single_versus_double(self):
        self.rows[1]['multi'] = self.rows[1]['edges'] + 1
        self.reject(self.rows)

    def test_first_instead_of_miss(self):
        x = next(x for x in self.rows if x['changed'] > 0)
        x['selectedWrong'] = x['firstWrong']
        x['changed'] = 0
        self.reject(self.rows)

    def test_missed_edges(self):
        self.rows[0]['missEdges'] = self.rows[0]['wrong'] + 1
        self.reject(self.rows)

    def test_shadow_count(self):
        self.rows[1]['scWrong'] += 1
        self.reject(self.rows)

    def test_change_count(self):
        self.rows[-1]['changed'] += 1
        self.reject(self.rows)

    def test_last_clock(self):
        next(x for x in self.rows if x['image'] == 'dijkstra' and x['prefer'])['last'] -= 1
        self.reject(self.rows)

    def test_replace_baseline(self):
        x = next(x for x in self.rows if x['image'] == 'dijkstra' and not x['prefer'])
        x['last'] += 1
        x['clocks'] += 1
        self.reject(self.rows)

    def test_whole_is_not_interval(self):
        next(x for x in self.rows if x['image'] == 'fir')['first'] = 1
        self.reject(self.rows)
