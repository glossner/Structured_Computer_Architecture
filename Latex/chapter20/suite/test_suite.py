from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from suite.report import control,check,verify,read,partition


class Comparison(unittest.TestCase):
    def test_generated(self):
        verify()

    def test_gm_and_total(self):
        data=partition(check(read(),control()))
        for row in data['All 22']:
            self.assertEqual(row['retired'],54836398)
            self.assertEqual(row['opportunities'],row['retired']+row['partialSlots']+row['emptySlots'])
            self.assertNotAlmostEqual(row['ipc'],row['gm'])
        self.assertEqual([r['images'] for r in data['Embench']],[19,19])

    def test_short_not_timed(self):
        d=partition(check(read(),control()))
        self.assertEqual([r['retired'] for r in d['CoreMark']],[405020,405020])
        self.assertEqual([r['clocks'] for r in d['CoreMark']],[98850,85381])

    def test_missing(self):
        with self.assertRaisesRegex(ValueError,'coverage'):
            check(read()[:-1],control())

    def bad(self,field,value):
        rows=read()
        r=next(x for x in rows if x['width']==10)
        r[field]=value
        with self.assertRaises(ValueError):
            check(rows,control())

    def test_wrong_elf(self):
        self.bad('elf','changed')

    def test_duplicated_loss(self):
        self.bad('fullPrefix',1)

    def test_nominal_width(self):
        self.bad('grants',100000000)

    def test_window(self):
        self.bad('livePeak',161)

    def test_fetch(self):
        self.bad('admittedFull',999999999)

    def test_missing_clock(self):
        self.bad('commit0',999999999)

    def test_paths(self):
        from suite.paths import HERE, read as read_intervals, compute
        data = read_intervals(HERE / 'paths.csv')
        results = compute(data)
        self.assertEqual(results[0][1:], (26690,7944,7918,25808,25696))
        for key in ('a','last','stream','retired'):
            with self.subTest(key=key):
                altered = [dict(r) for r in data]
                altered[1][key] = '0'
                with self.assertRaises(ValueError):
                    compute(altered)

    def test_shadow(self):
        from suite.direction import HERE, read as read_modes, evaluate
        data=read_modes(HERE/'direction.csv')
        rows=evaluate(data)
        self.assertEqual(int(data[1]['tageWrong']),2924)
        self.assertEqual((rows[1][2],rows[2][2]),(2931,76471))
        self.assertEqual((rows[1][4],rows[2][4]),(294801,298567))
        self.assertEqual(rows[2][5]-rows[1][5],289831)
        data[2]['wrong']=data[1]['tageWrong']
        with self.assertRaises(ValueError):
            evaluate(data)

    def test_correction(self):
        from suite.direction import HERE, read as read_modes, evaluate
        data=read_modes(HERE/'direction.csv')
        data[-1]['harmed']=str(int(data[-1]['harmed'])+1)
        with self.assertRaises(ValueError):
            evaluate(data)

    def test_worked_correction(self):
        from suite.direction import HERE, read as read_modes
        case = read_modes(HERE/'direction.csv')[-1]
        self.assertEqual([int(case[k]) for k in ('tageWrong','fixed','harmed','scWrong')],
                         [3608,266,18070,21412])


class ProductBudget(unittest.TestCase):
    def setUp(self):
        from suite import products
        self.rows=products.read(products.HERE/'products.csv')
        self.ref=products.read(products.HERE.parent/'tide/timed.csv')
        self.check=products.check

    def test_costs(self):
        data=self.check(self.rows,self.ref)
        for seed,expected in [('gzu',841),('gzu-validation',8355)]:
            a,b=(data[seed,k] for k in ('rapids10','rapids10x4'))
            self.assertEqual(int(b['clocks'])-int(a['clocks']),expected)

    def test_pair_by_image(self):
        self.rows[1]['linked']=self.rows[0]['linked']
        with self.assertRaises(ValueError):
            self.check(self.rows,self.ref)

    def test_inclusive_end(self):
        self.rows[2]['last']=str(int(self.rows[2]['last'])-1)
        with self.assertRaises(ValueError):
            self.check(self.rows,self.ref)

    def test_whole_work(self):
        self.rows[3]['timed']=self.rows[3]['whole_retired']
        with self.assertRaises(ValueError):
            self.check(self.rows,self.ref)

    def test_positions_are_not_harts(self):
        self.rows[2]['active']='4'
        with self.assertRaises(ValueError):
            self.check(self.rows,self.ref)
