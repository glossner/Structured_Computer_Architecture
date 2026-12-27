"""Reject changes of measurement scope or policy as well as arithmetic errors."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from grove import report as r


class GroveChecks(unittest.TestCase):
    def test_complete(self):
        r.verify()

    def test_counterexample(self):
        rows=r.read('directed')
        rows[0]['taken']='157'
        with self.assertRaisesRegex(ValueError,'fall-through'):
            r.directed(rows)

    def test_kill_order(self):
        rows=r.read('directed')
        rows[-1]['stream']='0'*64
        with self.assertRaisesRegex(ValueError,'architectural'):
            r.directed(rows)

    def test_shadow(self):
        rows=r.read('cold')
        next(x for x in rows if x['program']=='coremark' and x['grove']=='2')['tageWrong']='3242'
        with self.assertRaisesRegex(ValueError,'shadow'):
            r.pilots(rows)

    def test_correction(self):
        rows=r.read('model')
        rows[0]['fixes']='0'
        with self.assertRaisesRegex(ValueError,'correction'):
            r.replay(rows)

    def test_small_model(self):
        rows=r.read('model')
        with self.assertRaisesRegex(ValueError,'sweep'):
            r.replay(rows[:-1])

    def bad(self,name,key,value,why):
        tables={k:r.read(k) for k in ('groups','threads','demand','timed')}
        tables[name][-1][key]=value
        with self.assertRaisesRegex(ValueError,why):
            r.measure(*tables.values(),r.replay(r.read('model')))

    def test_edge_scope(self):
        self.bad('timed','trained','0','edge count')

    def test_hart(self):
        self.bad('threads','hart','1','hart')

    def test_window(self):
        self.bad('threads','begin','11905','timer')

    def test_prefix(self):
        self.bad('groups','image','f'*64,'ELF')

    def test_timed_branches(self):
        self.bad('timed','taken','1','conditional stream')

    def test_policy(self):
        self.bad('timed','wrong','0','selector')

    def test_only_timed(self):
        self.bad('groups','makespan','1','timer clocks')
