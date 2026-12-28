"""Check the paths and worked answers for the isolated Cairn10 maps."""
from decimal import Decimal
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from blocks import report as r


class Measurement(unittest.TestCase):
    def setUp(self):
        self.rows = r.load(HERE / 'modules.csv')
        self.d = r.verify_rows(self.rows)

    def test_table(self):
        self.assertEqual(self.d, r.verify())

    def test_missing_or_repeated_record(self):
        for data in [self.rows[1:], self.rows + [self.rows[0]]]:
            with self.assertRaisesRegex(ValueError, 'module set'):
                r.verify_rows(data)

    def test_wrong_elaboration(self):
        self.d['double']['top'] = self.d['single']['top']
        with self.assertRaisesRegex(ValueError, 'elaboration'):
            r.verify_rows(self.rows)

    def test_missing_setup(self):
        self.d['quotient']['setup_ps'] = '0'
        with self.assertRaisesRegex(ValueError, 'register budget'):
            r.verify_rows(self.rows)

    def test_omitted_interface(self):
        self.d['product']['overall_ps'] = self.d['product']['r2r_ps']
        with self.assertRaisesRegex(ValueError, 'boundary'):
            r.verify_rows(self.rows)

    def test_limiting_classes(self):
        self.assertEqual([k for k,v in self.d.items() if v['overall_from'] != v['launch']],
                         ['product', 'short'])
        item = self.d['short']
        self.assertEqual(item['overall_from'], 'io_addend[65]')
        self.assertEqual(Decimal(item['inputs_ps']) - Decimal(item['r2r_ps']),
                         Decimal('313.2920'))
        self.assertEqual(self.d['product']['overall_from'], 'io_a[3]')

    def test_stage_order(self):
        a, b = self.d['double'], self.d['doubleroot']
        self.assertEqual((a['levels'], b['levels']), ('129', '97'))
        self.assertEqual((a['logic_ps'], b['logic_ps']), ('3183.7065', '3816.7046'))
        self.assertEqual((b['launch'], b['capture']),
                         ('last_REG_2_root', 'last_REG_3_remainder[55]'))

    def test_route_and_context(self):
        p = self.d['route']
        self.assertEqual((p['launch'], p['capture'], p['buffers']), ('count[1]', 'cursor[0]', '7'))
        self.assertEqual((p['buffer_ps'], p['logic_ps']), ('462.8415', '1109.1741'))
        item = self.d['long']
        self.assertEqual(item['launch'], 'FractionPipe_1.last_REG_1_root')
        self.assertEqual(item['capture'], 'FractionPipe_3.last_REG_2_remainder[30]')

    def test_shared_allocation(self):
        p = self.d['intake']
        self.assertEqual((p['launch'], p['capture'], p['levels']),
                         ('occupied_1[28]', 'cells_ext.Memory[44][9]', '219'))
        self.assertEqual((p['cells'], p['flops']), ('2102512', '13958'))
        self.assertEqual([Decimal(p[k]) for k in ('cq_ps', 'logic_ps', 'setup_ps', 'r2r_ps')],
                         list(map(Decimal, ('47.9574', '6871.8578', '20.9762', '6940.7915'))))
        self.assertGreater(Decimal(p['r2r_ps']), max(Decimal(v['overall_ps'])
                           for k,v in self.d.items() if k != 'intake'))


if __name__ == '__main__':
    unittest.main()
