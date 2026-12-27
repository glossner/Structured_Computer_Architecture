from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harbor.report import read,verify,verify_starts,verify_ports,verify_short


class Ports(unittest.TestCase):
    def test_panels(self):
        verify()

    def bad(self,key,value):
        data=read('harbor')
        data[-1][key]=value
        with self.assertRaises(ValueError):
            verify_ports(read('cove'),data)

    def test_too_many_grants(self):
        self.bad('grants',999999)

    def test_offer_is_not_a_transfer(self):
        self.bad('both42',997)

    def test_depth(self):
        self.bad('peak',49)

    def test_active(self):
        self.bad('mixed',0)

    def test_lost_case(self):
        with self.assertRaises(ValueError):
            verify_ports(read('cove'),read('harbor')[1:])

    def test_lost_credit(self):
        data=read('starts')
        data[-1]['g2']-=1
        with self.assertRaises(ValueError):
            verify_starts(data)

    def test_wrong_hart(self):
        data=read('starts')
        data[-1]['interval1']=0
        with self.assertRaises(ValueError):
            verify_starts(data)

    def test_inherited_result(self):
        data=read('short')
        data[-1]['clocks']-=1
        with self.assertRaises(ValueError):
            verify_short(data,read('../rapids/short'))
