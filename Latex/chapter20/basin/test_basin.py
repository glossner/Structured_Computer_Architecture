"""Detect changes of image, occupancy, labels and window-control match."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from basin import report as b


class Capacity(unittest.TestCase):
    def bad(self,p,k,**changes):
        rows=b.read()
        b.check(rows)
        r,=[row for row in rows if row['case']==k and row['program']==p]
        r.update(changes)
        with self.assertRaises(ValueError):
            b.check(rows)

    def test_control(self):
        self.bad('coremark','base',cycles='90000')

    def test_no_old_meters(self):
        self.bad('coremark','base',loads_peak='0')

    def test_work(self):
        self.bad('fir','previous',elf='different')

    def test_full_with_headroom(self):
        self.bad('coremark','wide',loads_full='1')

    def test_peaks(self):
        self.bad('fir','small',unfinished_peak='65')

    def test_scope(self):
        self.bad('coremark','credits-160-32',controls='64')

    def test_interaction(self):
        self.bad('coremark','cap-160-96-32',cycles='91455')
