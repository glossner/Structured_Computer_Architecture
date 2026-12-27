"""Check architectural credits, wrong-path accounting and timer boundaries."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from weave import report as w


class TestWeave(unittest.TestCase):
    def test_probes(self):
        self.assertEqual(len(w.directed(w.read('probes'))),12)

    def test_no_pulse(self):
        rows=w.read('probes')
        rows[0]['pairIssued']=rows[0]['pairRetired']='0'
        with self.assertRaisesRegex(ValueError,'coverage'):
            w.directed(rows)

    def test_hidden_prefix(self):
        rows=w.read('probes')
        rows[-2]['pc']='80000c44'
        with self.assertRaisesRegex(ValueError,'interrupt prefix'):
            w.directed(rows)

    def test_bad_joint(self):
        row=w.read('probes')[0]
        row['together']=str(1+int(row['together']))
        with self.assertRaisesRegex(ValueError,'store grants'):
            w.counts(row)

    def test_potential(self):
        row=w.read('pairs')[0]
        row['sites']='0'
        with self.assertRaisesRegex(ValueError,'eligibility'):
            w.scans(row)

    def test_writes(self):
        row=w.read('pairs')[0]
        row['distinct']=row['eligible']
        with self.assertRaisesRegex(ValueError,'categories'):
            w.scans(row)

    def test_more_than_issued(self):
        row=w.read('probes')[0]
        row['pairIssued']='0'
        with self.assertRaisesRegex(ValueError,'pair order'):
            w.counts(row)

    def test_interval(self):
        rows=w.read('timed')
        rows[0]['last']=str(int(rows[0]['last'])+1)
        with self.assertRaisesRegex(ValueError,'clock boundary'):
            w.comparison(rows,w.read('pairs'))

    def test_image(self):
        rows=w.read('timed')
        rows[1]['image']=rows[0]['image']
        with self.assertRaisesRegex(ValueError,'benchmark identity'):
            w.comparison(rows,w.read('pairs'))

    def test_gates(self):
        w.verify()


if __name__=='__main__':
    unittest.main()
