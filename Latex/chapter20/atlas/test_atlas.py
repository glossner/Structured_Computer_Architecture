from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from atlas.report import read, verify, panels, check_timer


class TestAtlas(unittest.TestCase):
    def test_tables(self):
        verify()

    def test_dropped_case(self):
        with self.assertRaises(ValueError):
            panels(read('access')[:-1])

    def test_reject_stale_or_serial(self):
        for name,key,value in [('alias','peakU','1'),('alias','events','wrong'),
                               ('remap','faults',''),('pmp','reads','1'),
                               ('tor','writes','1'),('revoke','reads','0')]:
            with self.subTest(name=name,field=key):
                rows=read('access')
                next(r for r in rows if r['program']=='atlas-'+name)[key]=value
                with self.assertRaises(ValueError):
                    panels(rows)

    def test_reject_wrong_store_or_resume(self):
        for key in ['pc','x30','x11','prefix']:
            rows=read('prefix')
            rows[0][key]='0'
            with self.assertRaises(ValueError):
                check_timer(rows)


if __name__=='__main__':
    unittest.main()
