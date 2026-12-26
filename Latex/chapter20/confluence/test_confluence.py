"""Check measurement boundaries and catch common accounting mistakes."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from confluence import report as r


class TestConfluence(unittest.TestCase):
    def setUp(self):
        self.g,self.h,self.d = [r.read(x) for x in ('groups','threads','demand')]

    def reject(self, group, field, value, message):
        group[field] = value
        with self.assertRaisesRegex(ValueError,message):
            r.validate(self.g,self.h,self.d)

    def test_generated(self):
        r.verify()

    def test_wrong_program(self):
        self.reject(self.g[0],'image',self.g[1]['image'],'input hash')

    def test_phase(self):
        self.reject(self.d[0],'tagMiss','-1','first probe')

    def test_work(self):
        self.reject(self.h[0],'timed','1','Spike bounds')

    def test_makespan(self):
        g = self.g[-1]
        g['makespan'] = str(int(g['makespan'])-1)
        g['ipc'] = '%.9f'%(int(g['timed'])/int(g['makespan']))
        with self.assertRaisesRegex(ValueError,'makespan'):
            r.validate(self.g,self.h,self.d)

    def test_nonexclusive_stalls(self):
        self.reject(self.h[-1],'noCommitHist','0 0 0 0 0 0 0 0 0','histogram count')

    def test_lending(self):
        self.reject(self.h[-1],'mixedAbove4','0','slot loans')

    def test_no_duplicate_rows(self):
        self.h.append(self.h[0])
        with self.assertRaisesRegex(ValueError,'duplicate'):
            r.validate(self.g,self.h,self.d)


    def test_paired_commit_count(self):
        rows = r.read('probes')
        row = next(a for a in rows if a['test']=='burst2' and a['mode']=='direct')
        row['commit8'] = row['all8']
        with self.assertRaisesRegex(ValueError, 'worked retire'):
            r.check_probes(rows)
