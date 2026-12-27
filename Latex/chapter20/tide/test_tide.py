"""Malformed receipts must not turn retries or squashes into successes."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from tide import report as t


class TestTide(unittest.TestCase):
    def test_probes(self):
        self.assertEqual(len(t.directed(t.read('probes'))),38)
        t.ordering(t.read('events'))

    def test_disabled_start(self):
        r=next(r for r in t.read('probes') if r['started']=='32')
        r['enabled']='0'
        with self.assertRaisesRegex(ValueError,'disabled'):
            t.account(r)

    def test_double_charge(self):
        r=next(r for r in t.read('probes') if int(r['abandoned'])>0)
        r['clean']=r['started']
        with self.assertRaisesRegex(ValueError,'classification'):
            t.account(r)

    def test_erase_fault(self):
        rows=t.read('probes')
        next(r for r in rows if r['test']=='deny')['traps']='0'
        with self.assertRaisesRegex(ValueError,'late denial'):
            t.directed(rows)

    def test_bad_interleaving(self):
        rows=t.read('events')
        rows[1]['read']=rows[1]['store']
        with self.assertRaisesRegex(ValueError,'event order'):
            t.ordering(rows)

    def test_loss_of_peer(self):
        rows=[r for r in t.read('probes') if r['h']=='0']
        with self.assertRaisesRegex(ValueError,'coverage'):
            t.directed(rows)

    def test_missing_work(self):
        rows=t.read('timed')
        rows[0]['timed']=str(int(rows[0]['timed'])-1)
        with self.assertRaisesRegex(ValueError,'retirement interval'):
            t.compare(rows)

    def test_tables(self):
        t.verify()


if __name__=='__main__':
    unittest.main()
