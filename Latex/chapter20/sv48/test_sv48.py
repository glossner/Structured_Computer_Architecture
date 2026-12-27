"""Prevent an accepted fault from silently changing the architectural prefix."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from sv48 import report as r


class TranslationChecks(unittest.TestCase):
    def test_control(self):
        r.verify()

    def test_lost_walk(self):
        w=r.read('walks')
        w[0]['concurrent']='3'
        with self.assertRaisesRegex(ValueError,'concurrent'):
            r.walks(w)

    def test_extra_access(self):
        w=r.read('walks')
        w[3]['pteBeats']='605'
        with self.assertRaisesRegex(ValueError,'walker counts'):
            r.walks(w)

    def test_fetch_not_jump(self):
        f=r.read('faults')
        f[4]['pc']='800000ac'
        with self.assertRaisesRegex(ValueError,'precise trap'):
            r.guests(r.read('trials'),f)

    def test_store_not_load(self):
        f=r.read('faults')
        f[-1]['cause']='d'
        with self.assertRaisesRegex(ValueError,'precise trap'):
            r.guests(r.read('trials'),f)

    def test_missing_upper_vpn(self):
        f=r.read('faults')
        f[1]['tval']='0'
        with self.assertRaisesRegex(ValueError,'precise trap'):
            r.guests(r.read('trials'),f)

    def test_mode_is_a_separate_control(self):
        g=r.read('trials')
        g[-1]['compared']='26'
        with self.assertRaisesRegex(ValueError,'reference scope'):
            r.guests(g,r.read('faults'))

    def test_fault_order(self):
        f=r.read('faults')
        f[0]['cycle']=f[1]['cycle']
        with self.assertRaisesRegex(ValueError,'fault order'):
            r.guests(r.read('trials'),f)


if __name__=='__main__':
    unittest.main()
