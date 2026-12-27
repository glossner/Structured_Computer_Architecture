"""Distinguish a queue tag hit from a successor correction or empty service."""
from pathlib import Path
import csv
import sys

ROOT=Path(__file__).resolve().parent


def read(file):
    with (ROOT/file).open(newline='') as f:
        return list(csv.DictReader(f))


def need(test,label):
    if not test:
        raise ValueError(label)


def check(rows,prior):
    baseline={r['program']:r for r in prior
              if (r['ports'],r['grove'],r['fold'],r['weave']) == ('4','1','3','1')}
    by={}
    for r in rows:
        name=r['guest']
        old=baseline[name]
        need(all(r[k]==old[k] for k in ('elf','retired')),name)
        a={k:int(v) for k,v in r.items() if k not in ('guest','elf')}
        m=a['mode']
        need(m in (0,1,2) and min(a.values())>=0,m)
        need(a['enqueued']==a['accepted']+a['dropped']+a['live'],'descriptor accounting')
        need(max(a['hits'],a['repaired'])<=a['accepted'],'unconsumed route')
        need(max(a['windowFull'],a['noSupply'],a['bubbles'],a['full'])<=a['clocks'],'interval')
        need(a['fallback']<=a['bubbles'],'bypass of nonempty queue')
        need(a['live']<=a['peak']<=4,'depth')
        if m==0:
            need(not any(a[k] for k in ('enqueued','clears','bubbles','full','peak')),name)
        else:
            need(a['accepted']>0 and a['peak']==4,name)
        need((a['fallback']>0)==(m==2),'unexpected fallback')
        need(a['sameCounters']==int(m!=1),'counter comparison')
        if m!=1:
            need(a['clocks']==int(old['cycles']),'prior control')
        by[name,m]=a
    need(len(by)==len(rows)==6,'missing policy')
    for p in baseline:
        for field in ('windowFull','noSupply','clocks'):
            need(by[p,0][field]==by[p,2][field],field)
    return by


def table(idx):
    lines=[r'\begin{center}\small',r'\begin{tabular}{llrrrrr}\hline',
           r'Guest & Policy & Clocks & No supply & Accepted & Repaired & Bypassed\\ \hline']
    for p,name in [('coremark','CoreMark'),('fir','FIR')]:
        for m,policy in enumerate(('Live','Queued','Fallback')):
            r=idx[p,m]
            values=[format(r[k],',') for k in ('clocks','noSupply','accepted','repaired','fallback')]
            lines.append(' & '.join([name,policy]+values)+r'\\')
    return '\n'.join(lines+[r'\hline\end{tabular}',r'\end{center}'])+'\n'


def verify(write=False):
    idx=check(read('routes.csv'),read('../rapids/short.csv'))
    r=idx['coremark',1]
    need([r[k] for k in ('hits','accepted','repaired','dropped','enqueued','live')]==
         [52378,53465,24684,4438,57903,0],'worked example')
    need(r['clocks']-idx['coremark',0]['clocks']==10633,'CoreMark cost')
    need(idx['fir',1]['clocks']-idx['fir',0]['clocks']==131,'FIR cost')
    text=table(idx)
    f=ROOT/'panels.tex'
    if write:
        f.write_text(text)
    need(text==f.read_text(),'regenerate table')
    print('Horizon10 checked both controls and all three route policies.')


if __name__=='__main__':
    verify('--write' in sys.argv)
