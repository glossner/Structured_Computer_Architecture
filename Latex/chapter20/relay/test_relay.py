"""Send invalid measurements through the same checks used by the chapter."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from relay import report as r


class Probes(unittest.TestCase):
    def test_complete(self):
        r.verify(probes=True)

    def test_replay_is_not_the_trap(self):
        rows = r.read('fault')
        rows[0]['trap'] = rows[0]['replay']
        with self.assertRaises(ValueError):
            r.precise(rows)

    def test_equal_bits_invalid_name(self):
        rows = r.read('directed')
        row = next(x for x in rows if x['test']=='false_link' and x['policy']=='2')
        row['alias'] = '0'
        with self.assertRaisesRegex(ValueError,'wrong name'):
            r.directed(rows)

    def test_inactive(self):
        rows = r.read('directed')
        row = next(x for x in rows if x['policy']=='0')
        row['vp'] = '1'
        with self.assertRaisesRegex(ValueError,'inactive policy'):
            r.directed(rows)

    def test_retirement_stream(self):
        rows = r.read('directed')
        rows[-1]['stream'] = '0'*64
        with self.assertRaisesRegex(ValueError,'architectural stream'):
            r.directed(rows)

    def test_rate(self):
        rows = r.read('rates')
        rows[0]['independent_rate'] = '1.5'
        with self.assertRaisesRegex(ValueError,'rate'):
            r.verify_rates(rows)


class Applications(unittest.TestCase):
    def setUp(self):
        self.g,self.h,self.d = (r.read(x) for x in ('groups','threads','demand'))

    def test_generated(self):
        r.verify()

    def test_program_effects(self):
        rows = list(r.paired(r.programs(r.read('classics'))))
        runs = [q for q in rows if q['images']==1]
        self.assertEqual([sum(q['saved'] * k > 0 for q in runs) for k in (1,-1)], [1,15])
        self.assertEqual(sum(q['saved']==0 for q in runs), 6)
        self.assertEqual(sum(q['saved'] for q in runs), -550637)
        by_name = {q['program']: q for q in runs}
        self.assertEqual(by_name['nsichneu']['uses'], 77248)
        self.assertEqual(by_name['nsichneu']['saved'], 0)
        self.assertEqual(by_name['matmult-int']['wrong'], 19264)
        self.assertEqual(by_name['dhrystone']['saved'], 81)

    def test_different_seed(self):
        self.g[-1]['source'] = '0'*64
        with self.assertRaisesRegex(ValueError,'changed GU input'):
            r.validate(self.g,self.h,self.d)

    def test_lost_offer(self):
        self.h[-1]['discarded'] = str(int(self.h[-1]['discarded'])+1)
        with self.assertRaisesRegex(ValueError,'prediction balance'):
            r.validate(self.g,self.h,self.d)

    def test_partial_hart(self):
        self.h[-1]['end'] = str(int(self.h[-1]['end'])-1)
        with self.assertRaisesRegex(ValueError,'Spike interval'):
            r.validate(self.g,self.h,self.d)

    def test_launch_envelope(self):
        self.g[-1]['makespan'] = str(int(self.g[-1]['makespan'])-1)
        with self.assertRaisesRegex(ValueError,'timer union'):
            r.validate(self.g,self.h,self.d)

    def test_different_program(self):
        rows = r.read('classics')
        rows[-1]['elf'] = '0'*64
        with self.assertRaisesRegex(ValueError,'whole-program identity'):
            r.programs(rows)


if __name__=='__main__':
    unittest.main()
