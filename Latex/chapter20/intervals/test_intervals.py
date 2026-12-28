from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from intervals import report as r


class Intervals(unittest.TestCase):
    def setUp(self):
        self.rows = r.table(r.HERE / 'solo.csv')
        self.prior = r.control()

    def reject(self, row, k, v, why):
        self.rows[row][k] = str(v)
        with self.assertRaisesRegex(ValueError, why):
            r.validate(self.rows, self.prior)

    def test_panel(self):
        self.assertEqual(len(r.verify()), 6)

    def test_duplicate_seed(self):
        self.rows[-1] = self.rows[0]
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            r.validate(self.rows, self.prior)

    def test_linked_guest(self):
        self.reject(1, 'linked', self.rows[0]['gu'], 'same work')

    def test_crc(self):
        self.reject(1, 'crc', self.rows[-1]['crc'], 'same work')

    def test_inclusive(self):
        self.reject(0, 'last', int(self.rows[0]['last']) - 1, 'inclusive')

    def test_train_edges(self):
        self.reject(1, 'selectedWrong', int(self.rows[1]['firstWrong']) + 1, 'moved grant')

    def test_no_harbor_writer_counts(self):
        self.reject(0, 'changed', 0, 'no priority')

    def test_timer_does_not_include_setup_errors(self):
        self.reject(1, 'timed_wrong', int(self.rows[1]['wholeWrong']) + 1, 'errors outside')

    def test_training_control_agreement(self):
        self.reject(1, 'redirects', int(self.rows[1]['redirects']) + 1, 'cumulative control')

    def test_slot_identity(self):
        self.reject(2, 'partialSlots', int(self.rows[2]['partialSlots']) + 1, 'retirement slots')

    def test_occupancy_domain(self):
        self.reject(2, 'roi_live_full', self.rows[2]['whole'], 'timed occupancy')

    def test_whole_and_timed_budgets(self):
        p = r.verify()['gzu', 1]
        self.assertEqual((p['clocks'], p['whole']), (5645862, 5655133))
        self.assertEqual((p['zeroSlots'], p['partialSlots']), (976210, 21201530))
        self.assertEqual((p['full'], p['roi_live_full']), (3167176, 54969))
        self.assertAlmostEqual(p['roi_live_sum'] / p['clocks'], 146.70, places=2)
        self.assertEqual(p['missEdges'] - p['firstWrong'], 16370)
        self.assertAlmostEqual(100 * p['changed'] / p['wholeTrained'], 0.59, places=2)
        self.assertAlmostEqual(100 * p['timed_wrong'] / p['timed_branches'], 0.614, places=3)
        self.assertAlmostEqual(1000 * p['timed_wrong'] / p['timed'], 0.935, places=3)

    def test_worked_clock_ratios(self):
        data = r.verify()
        for seed, saving, errors, percentage in zip(r.SEEDS, (783437, 707387),
                                                    (114228, 98985), (12.19, 11.13)):
            a, b = (data[seed, p] for p in (0, 1))
            self.assertEqual(a['clocks'] - b['clocks'], saving)
            self.assertEqual(a['timed_wrong'] - b['timed_wrong'], errors)
            self.assertAlmostEqual(100 * saving / a['clocks'], percentage, places=2)
        a, b = (data['gzu', p] for p in (0, 1))
        self.assertAlmostEqual(a['clocks'] / b['clocks'], 1.13876, places=5)
        self.assertEqual(round(1.1 * b['clocks']), 6210448)
        self.assertAlmostEqual(a['roi_live_sum'] / a['clocks'], 125.96, places=2)
