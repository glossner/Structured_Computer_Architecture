from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fjord.collect import transfer
from fjord.report import budget, kernels, ports, programs, receipts, verify


class FPTransfer(unittest.TestCase):
    def test_hsd(self):
        for size in (1, 2, 3):
            self.assertEqual(transfer(size << 12 | 7), 'load')
            self.assertEqual(transfer(size << 12 | 39), 'store')

    def test_compressed(self):
        for quadrant in (0, 2):
            self.assertEqual(transfer(1 << 13 | quadrant), 'load')
            self.assertEqual(transfer(5 << 13 | quadrant), 'store')
        self.assertEqual(transfer(1 << 13 | 1), 'other')

    def test_vector_integer(self):
        for op in (7, 39):
            for size in (0, 5, 6, 7):
                self.assertEqual(transfer(size << 12 | op), 'other')
        for op in (3, 35):
            self.assertEqual(transfer(3 << 12 | op), 'other')

    def test_panels(self):
        verify()

    def test_demand(self):
        rows = receipts()['transfers']
        self.assertEqual(budget(rows)['st'], (8411, 2842))
        rows[0]['flh'] = '1'
        with self.assertRaises(ValueError):
            budget(rows)

    def test_no_credit_for_offers(self):
        rows = receipts()['fjord']
        next(r for r in rows if r['memory'] == 'direct')['longest42'] = '0'
        with self.assertRaises(ValueError):
            ports(rows, True)

    def test_duplicate_hart(self):
        rows = receipts()['harbor']
        with self.assertRaises(ValueError):
            ports(rows + [rows[-1]], False)

    def test_one_different_input(self):
        rows = receipts()['kernels']
        rows[-1]['inputs'] = 'unmatched'
        with self.assertRaises(ValueError):
            kernels(rows)

    def test_off_by_one(self):
        rows = receipts()['kernels']
        rows[0]['last'] = str(int(rows[0]['last']) + 1)
        with self.assertRaises(ValueError):
            kernels(rows)

    def test_do_not_substitute_another_guest(self):
        rows = receipts()['kernels']
        sor = next(r for r in rows if r['kernel'] == 'SOR' and r['core'] == 'fjord')
        other = next(r for r in receipts()['whole'] if r['program'] == 'st' and r['core'] == 'fjord')
        for k in ('wide_loads', 'wide_stores'):
            sor[k] = other[k]
        with self.assertRaises(ValueError):
            kernels(rows)

    def test_intervals_add(self):
        rows = receipts()['kernels']
        rows[0]['gap_other'] = '0'
        with self.assertRaises(ValueError):
            kernels(rows)

    def test_baseline_is_fixed(self):
        src = receipts()
        rows = src['whole']
        target = next(r for r in rows if r['core'] == 'fjord' and r['program'] == 'coremark')
        target['cycles'] = str(int(target['cycles']) + 10)
        with self.assertRaises(ValueError):
            programs(rows, budget(src['transfers']))

    def test_program_digest(self):
        src = receipts()
        src['whole'][0]['reference'] = 'changed'
        with self.assertRaises(ValueError):
            programs(src['whole'], budget(src['transfers']))

    def test_sor_exercise(self):
        a, b = (r for r in receipts()['kernels'] if r['kernel'] == 'SOR')
        self.assertEqual(int(a['gap_load'])+int(a['gap_store']), 49331)
        self.assertEqual(int(a['kernel_cycles'])-int(b['kernel_cycles']), 54950)
        self.assertEqual([int(b['gap_' + k]) for k in ('load','store','other')], [16139,0,35421])

    def test_nbody_exercise(self):
        a,b = (r for r in receipts()['whole'] if r['program'] == 'nbody')
        saved = int(a['cycles']) - int(b['cycles'])
        empty = int(a['retire0']) - int(b['retire0'])
        self.assertEqual((saved,empty,saved-empty),(305284,251001,54283))
        self.assertEqual((int(a['retire10']), int(b['retire10'])),(801,9643))
        self.assertEqual(int(b['waiting']), 15153)
