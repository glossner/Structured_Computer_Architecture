"""Check that timed work and whole-guest edges stay in their own domains."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pooled import report as r


class Paired(unittest.TestCase):
    def setUp(self):
        self.one, self.pair = r.solo(), r.cohorts()
        self.g = list(map(r.number, r.table(r.HERE / 'pairs.csv')))
        self.h = list(map(r.number, r.table(r.HERE / 'harts.csv')))

    def reject(self, why):
        with self.assertRaisesRegex(ValueError, why):
            r.validate(self.h, self.g, self.one, self.pair)

    def test_both_seeds(self):
        rates = r.verify()
        self.assertEqual(len(rates), 6)
        for seed in r.SEEDS:
            self.assertEqual(rates[seed, -1], rates[seed, 0])
            for p in (0, 1):
                m = rates[seed, p]
                self.assertGreater(m['fairness'], 0.5)
                self.assertLessEqual(m['fairness'], 1.0)
                self.assertLessEqual(m['ipc'], m['ipc0'] + m['ipc1'] + 1e-10)

    def test_reference_guest(self):
        self.g[-1]['linked'] = self.g[-1]['gu']
        self.reject('two-hart executable')

    def test_missing_hart(self):
        self.h.pop()
        self.reject('hart keys')

    def test_duplicate_hart(self):
        self.h.append(self.h[-1])
        self.reject('hart keys')

    def test_unchanged_work(self):
        self.h[0]['timed'] -= 1
        self.reject('work per hart')

    def test_inclusive_end(self):
        self.h[0]['clocks'] -= 1
        self.reject('hart interval')

    def test_elapsed_time(self):
        self.g[1]['makespan'] += 1
        self.reject('envelope')

    def test_mixed(self):
        self.g[0]['mixed'] = 0
        self.reject('mixed issue')

    def test_control(self):
        self.h[0]['retries'] += 1
        self.reject('control behavior')

    def test_whole_clocks(self):
        self.g[0]['partialSlots'] += 1
        self.reject('retirement slot identity')

    def test_endpoints(self):
        groups, harts = r.validate(self.h, self.g, self.one, self.pair)
        data = r.earlier(groups)
        self.assertEqual(len(data), 7)
        self.assertEqual(data['Harbor10'], data['Cairn10 First'])
        k = ('gzu', 1)
        g = groups[k]
        h = [harts[k+(i,)] for i in (0, 1)]
        self.assertEqual([(x['first'], x['last']) for x in h],
                         [(10309, 9800792), (10582, 9797456)])
        self.assertEqual((g['work'], g['makespan']), (68718676, 9790484))
        self.assertEqual((g['mixed'], g['whole']), (9263462, 9803442))
        t = r.metrics(g, h, self.one[k])
        self.assertEqual(round(t['ipc'], 4), 7.0189)
        self.assertEqual(round(t['ipc0'] + t['ipc1'], 4), 7.0202)
        self.assertEqual(t['finish_skew'], 3336)
        self.assertGreater(t['fairness'], 0.9999)
        self.assertEqual(self.one[k]['clocks'] * 2 - g['makespan'], 1501240)
        self.assertEqual(groups['gzu', 0]['makespan'] - g['makespan'], 236149)

    def test_validation_cost(self):
        groups, harts = r.validate(self.h, self.g, self.one, self.pair)
        tag = 'gzu-validation'
        a, b = [groups[tag, p] for p in (0, 1)]
        self.assertEqual(a['work'], 68705926)
        self.assertEqual([[harts[tag, p, h]['timed_wrong'] for h in (0, 1)] for p in (0, 1)],
                         [[34014, 44251], [28058, 29043]])
        self.assertEqual(b['makespan'] - a['makespan'], 8953)
        self.assertEqual((a['noRetire'], b['noRetire']), (410548, 408214))
        self.assertEqual((a['whole'], b['whole']), (10389270, 10398294))
        self.assertEqual(b['whole'] - a['whole'] - b['noRetire'] + a['noRetire'], 11358)
