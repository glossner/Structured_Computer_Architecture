"""Negative controls for the Chapter 20 memory comparison."""
import sys
from pathlib import Path
from unittest import TestCase
sys.path.insert(0, str(Path(__file__).resolve().parent))
import report as terrace


class TestTerrace(TestCase):
    def setUp(self):
        self.control = terrace.index(terrace.read('../crest/direct'), 'core key')

    def test_published_tables(self):
        terrace.verify()

    def test_changed_stream(self):
        for key in ('elf', 'timed', 'begin', 'records', 'primeClocks'):
            rows = terrace.read('bare')
            rows[0][key] = '1'
            with self.subTest(key=key), self.assertRaises(ValueError):
                terrace.memory(rows, self.control)

    def test_wrong_warm_input(self):
        rows = terrace.read('bare')
        next(r for r in rows if r['policy']=='warm')['train'] = 'f'*64
        with self.assertRaises(ValueError):
            terrace.memory(rows, self.control)

    def test_post_stop_edge(self):
        rows = terrace.read('bare')
        r = rows[0]
        bins = [int(x) for x in r['timedHist'].split()]
        bins[0] += 1
        r['timedHist'] = ' '.join(map(str,bins))
        with self.assertRaises(ValueError):
            terrace.memory(rows, self.control)

    def test_wrong_interval_traffic(self):
        rows = terrace.read('linux')
        r = next(r for r in rows if r['policy']=='cached' and r['case']=='gzu')
        r['roi_peer'] = r['peer']
        with self.assertRaisesRegex(ValueError, 'Linux interval traffic'):
            terrace.users(rows, self.control)

    def test_port_boundary_with_same_clock_count(self):
        rows = terrace.read('bare')
        r = next(r for r in rows if (r['policy'], r['width'], r['case']) == ('cold','8','gzu'))
        bins = [int(x) for x in r['timedHist'].split()]
        bins[0] -= 1
        bins[-1] += 1
        r['timedHist'] = ' '.join(map(str, bins))
        with self.assertRaisesRegex(ValueError, 'mixed port boundaries'):
            terrace.memory(rows, self.control)

    def test_changed_linux_control(self):
        for key in ('firmware', 'kernel', 'initramfs', 'elf', 'final', 'stop', 'timed'):
            rows = terrace.read('linux')
            rows[0][key] = 'f'*64 if key!='timed' else '500'
            with self.subTest(key=key), self.assertRaises(ValueError):
                terrace.users(rows, self.control)

    def test_mistaken_fill_latency(self):
        rows = terrace.read('walk')
        r = rows[0]
        r['clocks'] = str(int(r['clocks'])-1)
        r['retries'] = str(int(r['retries'])-1)
        with self.assertRaisesRegex(ValueError, 'serialized delay'):
            terrace.capacity(rows)

    def test_replay_is_not_an_accepted_load(self):
        r = terrace.read('streams')[0]
        r['dAccept'] = str(int(r['dAccept'])+int(r['replay']))
        with self.assertRaisesRegex(ValueError, 'accepted data requests'):
            terrace.ports(r)

    def test_missing_capacity_control(self):
        with self.assertRaises(ValueError):
            terrace.capacity(terrace.read('walk')[2:])
