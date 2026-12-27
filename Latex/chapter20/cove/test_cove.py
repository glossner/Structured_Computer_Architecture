from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cove.report import compare,load,verify


class RoundPositions(unittest.TestCase):
    def test_source(self):
        verify()

    def test_duplicate_control(self):
        rows=load()
        rows[-1]=rows[0]
        with self.assertRaisesRegex(ValueError,'coverage'):
            compare(rows)

    def bad(self,row,col,value):
        rows=load()
        rows[row][col]=value
        with self.assertRaises(ValueError):
            compare(rows)

    def test_wrong_inputs(self):
        self.bad(1,'image','altered')

    def test_changed_retirement(self):
        self.bad(4,'stream','altered')

    def test_changed_vector_register(self):
        self.bad(2,'values','altered')

    def test_lost_exception(self):
        self.bad(6,'traps',2)

    def test_off_by_one(self):
        self.bad(4,'dependent',126)

    def test_conflicting_grants(self):
        self.bad(4,'mixed',171)

    def test_smaller_slice_is_not_whole(self):
        self.bad(5,'clocks',3349)
