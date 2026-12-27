"""Reproduce the width comparison, preserving retirement and register values."""
import csv
import hashlib
from itertools import product
from pathlib import Path
import sys


ROOT=Path(__file__).resolve().parent
SHA='08c3cc2c37ff5b81fbe9c747fed5addde99fde581303cfe4864c8189c1128ada'


def need(ok,why):
    if not ok:
        raise ValueError(why)


def load():
    data=(ROOT/'rounds.csv').read_text()
    need(hashlib.sha256(data.encode()).hexdigest()==SHA,'rounds.csv')
    text={'name','memory','image','stream','values'}
    return [{k:v if k in text else int(v) for k,v in r.items()}
            for r in csv.DictReader(data.splitlines())]


def compare(rows):
    by={(r['name'],r['memory'],r['positions']):r for r in rows}
    guests=('cove','cove-state')
    modes=('direct','terrace')
    need(len(rows)==len(by)==8 and set(by)==set(product(guests,modes,(2,6))),'coverage')
    for guest in guests:
        digests={(r['image'],r['stream'],r['values']) for r in rows if r['name']==guest}
        need(len(digests)==1,'same guest and results')
    for (guest,mode,width),r in by.items():
        state=guest=='cove-state'
        need((r['retired'],r['results'],r['traps'])==((52,4,3) if state else (570,372,0)),
             'architectural counts')
        if state:
            need(r['clocks']==(157 if mode=='direct' else 638),'state clocks')
            continue
        need(0<r['mixed']<=r['edge_count']<=r['clocks'],'co-issue')
        need(r['peak']==width and 0<r['at_limit']<=r['edge_count']-r['mixed']
             + (r['mixed'] if width<6 else 0),'shared budget')
        if mode=='direct':
            need(r['dependent']==1+63*2 and r['independent']==r['at_limit']==192//width,
                 'direct span')
        need(r['independent']+r['dependent']<=r['clocks']+1,'inclusive intervals')
    short=by['cove','direct',2]['clocks']-by['cove','direct',6]['clocks']
    need(short==65,'direct saving')
    a,b=(by['cove','terrace',w] for w in (2,6))
    need(a['clocks']==b['clocks']==3354 and a['independent']-b['independent']==5
         and a['dependent']==b['dependent']==174,'exposed delay')
    return by


def panel(by):
    lines=[r'\begin{tabular}{@{}lrrrrr@{}}\hline',
           r'Memory & Positions & Independent & Dependent & Mixed & Whole\\ \hline']
    for m,label in [('direct','Direct'),('terrace','Cached + 5')]:
        for width in (2,6):
            r=by['cove',m,width]
            values=[width]+[r[k] for k in ('independent','dependent','mixed','clocks')]
            lines.append(' & '.join([label]+[f'{v:,}' for v in values])+r'\\')
    return '\n'.join(lines+[r'\hline\end{tabular}',''])


def verify(write=False):
    txt=panel(compare(load()))
    p=ROOT/'panels.tex'
    if write:
        p.write_text(txt)
    need(p.read_text()==txt,'regenerate table')
    print('Cove10 verified two programs, two memory policies and two grant limits.')


if __name__=='__main__':
    verify('--write' in sys.argv)
