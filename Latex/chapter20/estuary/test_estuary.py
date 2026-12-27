"""Exercise operand roles, architectural streams and retirement windows separately."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from estuary import report as r


class Arithmetic(unittest.TestCase):
    def change(self,name,fn,match,**patch):
        rows=r.read(name)
        fn(rows)
        row,=[x for x in rows if all(x[k]==v for k,v in match.items())]
        row.update(patch)
        with self.assertRaises(ValueError):
            fn(rows)

    def test_dividers_shared(self):
        self.change('rates',r.scalar,dict(operation='fsqrt.s'),ops_per_group='6')

    def test_gap_includes_front_end_delay(self):
        self.change('addend',r.addends,dict(memory='terrace',precision='s',
                    role='chain',late='1'),gaps='63x2')

    def test_factor_still_needs_full_result(self):
        self.change('addend',r.addends,dict(memory='direct',precision='d',
                    role='factor',late='1'),gaps='63x2')

    def test_guest_verification(self):
        self.change('vector',r.vector,dict(core='estuary',test='inlet-rates',
                    memory='direct',late='1'),events='changed')

    def test_restart(self):
        self.change('vector',r.vector,dict(core='inlet',test='inlet-restart',
                    memory='terrace',late='-1'),results='lost prefix')

    def test_rate_versions(self):
        self.change('vector',r.vector,dict(core='estuary',test='inlet-rates',
                    memory='terrace',late='0'),writes='1386')

    def test_inclusive(self):
        self.change('bursts',r.bursts,dict(precision='s',op='acc24',
                    late='0',retired='96'),span='15')

    def test_parallel_accumulators(self):
        self.change('bursts',r.bursts,dict(precision='d',op='acc6',
                    late='1',retired='96'),gaps='80x0 15x1')

    def test_rows_are_unique(self):
        rows=r.read('bursts')
        with self.assertRaises(ValueError):
            r.bursts(rows[:-1]+rows[:1])
