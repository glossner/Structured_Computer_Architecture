"""Verify counter partitions, correct-path identities and timer scope."""
from unittest import TestCase
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from fold import report as study


class FoldStudy(TestCase):
    def test_all(self):
        self.assertEqual(len(study.verify()),9)

    def test_cannot_spend_grants_twice(self):
        rows = study.read('directed')
        row = next(r for r in rows if int(r['moves']))
        row['unready'] = str(int(row['unready'])+1)
        with self.assertRaisesRegex(ValueError,'unclassified source'):
            study.directed(rows)

    def test_no_surviving_copy(self):
        rows = study.read('directed')
        row = next(r for r in rows if r['test']=='killed_copy' and int(r['moves']))
        row['keptMoves'] = '1'
        with self.assertRaisesRegex(ValueError,'wrong path'):
            study.directed(rows)

    def test_same_architectural_trace(self):
        rows = study.read('directed')
        rows[-1]['stream'] = '0'*64
        with self.assertRaisesRegex(ValueError,'stream mismatch'):
            study.directed(rows)

    def test_separate_fir_image(self):
        rows = study.read('fir')
        rows[1]['elf'] = 'a'*64
        with self.assertRaisesRegex(ValueError,'FIR identity'):
            study.fir(rows)

    def test_fixed_timer(self):
        rows = study.read('threads')
        rows[-1]['last'] = str(int(rows[-1]['last'])+1)
        with self.assertRaisesRegex(ValueError,'ROI'):
            study.timed(study.read('groups'),rows,study.read('demand'))

    def test_aggregate_slots(self):
        rows = study.read('groups')
        rows[0]['issueTotal'] = '0 '*9
        with self.assertRaisesRegex(ValueError,'histogram count'):
            study.timed(rows,study.read('threads'),study.read('demand'))

    def test_cold_control(self):
        rows = study.read('groups')
        row = next(r for r in rows if r['mask']=='0')
        row['iLookup'] = str(int(row['iLookup'])+1)
        with self.assertRaises(ValueError):
            study.timed(rows,study.read('threads'),study.read('demand'))
