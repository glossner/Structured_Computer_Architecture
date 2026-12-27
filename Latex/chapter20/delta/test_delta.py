import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from delta.report import check, read, verify


class Delta(unittest.TestCase):
    def test_panel(self):
        verify()

    def reject(self, i, column, value):
        sets=[read(k) for k in ('half','spacing','exceptions')]
        sets[i][-1][column]=value
        with self.assertRaises(ValueError):
            check(*sets)

    def test_identity(self):
        self.reject(0,'payload','0'*64)

    def test_capture(self):
        self.reject(0,'captures','61')

    def test_interval(self):
        self.reject(1,'span','403')

    def test_shortcut(self):
        self.reject(1,'gaps','{1:31}')

    def test_flags(self):
        self.reject(2,'count','24')

    def test_work(self):
        self.reject(0,'retired','1468')

    def test_total(self):
        self.reject(0,'cycles','6368')
