"""Negative tests for credits, per-edge histograms and measurement boundaries."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from reach import report as r


class ReachChecks(unittest.TestCase):
    def test_accepted_data(self):
        r.verify()

    def test_overlong_group(self):
        row=r.read('directed')[0]
        row['decoded']+=' 0'
        with self.assertRaisesRegex(ValueError,'decoded'):
            r.equipment(row)

    def test_credit_limit(self):
        row=r.read('groups')[0]
        row['allocated']=' '.join(['0']*int(row['width'])+[row['cycles']])
        with self.assertRaisesRegex(ValueError,'overdraft'):
            r.equipment(row)

    def test_missing_sample(self):
        row=r.read('groups')[0]
        row['cycles']=str(int(row['cycles'])+1)
        with self.assertRaisesRegex(ValueError,'histogram'):
            r.equipment(row)

    def test_excess_bytes(self):
        row=r.read('groups')[0]
        row['bytes']=str(128*int(row['cycles'])+64)
        with self.assertRaisesRegex(ValueError,'bandwidth'):
            r.equipment(row)

    def test_missing_probe(self):
        with self.assertRaisesRegex(ValueError,'coverage'):
            r.directed(r.read('directed')[1:])

    def test_wrong_reference(self):
        rows=r.read('directed')
        rows[0]['reference']='0'*64
        with self.assertRaisesRegex(ValueError,'binary or Spike'):
            r.directed(rows)

    def test_issued_is_not_retired(self):
        row=r.read('groups')[0]
        row['issued']=row['retired']
        with self.assertRaisesRegex(ValueError,'issued'):
            r.equipment(row)

    def damaged(self,field,value,error):
        groups=r.read('groups')
        groups[0][field]=value
        with self.assertRaisesRegex(ValueError,error):
            r.timed(groups,r.read('timed'),r.read('demand'))

    def test_timed_as_whole(self):
        self.damaged('timed','34373590','benchmark identity')

    def test_move_timer(self):
        self.damaged('begin','1','retirement interval')

    def test_change_hart_mode(self):
        self.damaged('mixed','1','service')

    def test_substitute_program(self):
        self.damaged('image','e'*64,'benchmark identity')

    def test_arithmetic(self):
        self.damaged('ipc','5.044','IPC')

    def test_mismatched_turns(self):
        s=r.read('timed')
        s[0]['taken']='0'
        with self.assertRaisesRegex(ValueError,'directions'):
            r.timed(r.read('groups'),s,r.read('demand'))


if __name__=='__main__':
    unittest.main()
