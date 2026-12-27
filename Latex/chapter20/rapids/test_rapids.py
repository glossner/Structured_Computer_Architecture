from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rapids.report import MODES, programs, rates, read, verify


class TestRapids(unittest.TestCase):
    def test_report(self):
        verify()

    def test_unchanged_streams(self):
        for field,bad in [('retired','405021'),('elf','new'),('ports','8'),('fold','3')]:
            rows = read('short')
            rows[0][field] = bad
            with self.assertRaises(ValueError):
                programs(rows)
        with self.assertRaises(ValueError):
            programs(read('short')[:-1])

    def test_negative_result(self):
        idx = programs(read('short'))
        self.assertGreater(idx[MODES[1],'coremark',4],idx[MODES[1],'coremark',2])

    def test_groups_and_chains(self):
        for op,key,bad in [('mul','group_gaps','63x1'),('mulh','chain_gaps','63x2'),
                           ('mulw','full_groups','64'),('div','independent_rate','2.00000000'),
                           ('fdiv.d','elf_sha256','changed')]:
            rows = read('two')
            next(r for r in rows if r['operation'] == op)[key] = bad
            with self.assertRaises(ValueError):
                rates(read('../estuary/rates'),rows,read('four'))
