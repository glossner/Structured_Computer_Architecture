from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from bypass.report import check,read,verify


class TestAhead(unittest.TestCase):
    def test_panel(self):
        verify()

    def test_conservation(self):
        for key,bad in [('dropped','0'),('hits','53466'),('repaired','53466'),
                        ('peak','5'),('fallback','1'),('retired','1'),('elf','different')]:
            rows=read('routes.csv')
            rows[1][key]=bad
            with self.assertRaises(ValueError):
                check(rows,read('../rapids/short.csv'))

    def test_fallback(self):
        for key,bad in [('sameCounters','0'),('fallback','0'),('clocks','85382'),
                         ('noSupply','7848'),('bubbles','10')]:
            rows=read('routes.csv')
            rows[2][key]=bad
            with self.assertRaises(ValueError):
                check(rows,read('../rapids/short.csv'))
