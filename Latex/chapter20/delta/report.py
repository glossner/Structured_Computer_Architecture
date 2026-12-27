"""Reconcile Delta10 streams, retirement intervals and flag observations."""
import ast
import csv
import hashlib
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
HASH={
    'half':'12fd43b9fd0aa24f8bf9ceb7e7b2ddaf2278528a4e2ba4dc7b24d2d7db5b031e',
    'spacing':'81b6054811f3db566e09070885ac410e35f12297a55dba784272734688bc2209',
    'exceptions':'7fe879b7499c6a2bc783a8f16596f31b5a5d88cddb1569ce655c0ba65478dee2',
}
MODES=('direct','terrace')
OPS=('add','mul','acc','div','sqrt')


def need(valid,why):
    if not valid:
        raise ValueError(why)


def read(name):
    p=ROOT/(name+'.csv')
    need(hashlib.sha256(p.read_text().encode()).hexdigest()==HASH[name],name)
    return list(csv.DictReader(p.read_text().splitlines()))


def check(data,gaps,flags):
    totals={(r['guest'],r['memory'],int(r['late'])):r for r in data}
    need(len(totals)==len(data)==16,'run count')
    guests={'delta':(435,20,0),'delta-round':(3393,720,0),
            'delta-restart':(115,2,2),'delta-rates':(1467,708,0)}
    for guest,budget in guests.items():
        first=totals[guest,'direct',0]
        for mode in MODES:
            for late in range(2):
                r=totals[guest,mode,late]
                need(tuple(int(r[k]) for k in ('retired','vector','traps'))==budget,'work')
                need(all(r[k]==first[k] for k in ('elf','stream','payload')),'identity')
                need(int(r['captures'])==(62*late if guest=='delta-rates' else 0),'addends')
                if guest!='delta-rates':
                    need(r['cycles']==totals[guest,mode,0]['cycles'],'control clocks')
    timing={}
    for r in gaps:
        key=int(r['late']),r['form'],r['op'],r['pattern']
        n,span=int(r['n']),int(r['span'])
        h=ast.literal_eval(r['gaps'])
        need(sum(h.values())==n-1,'number of gaps')
        need(1+sum(k*v for k,v in h.items())==span,'inclusive clocks')
        timing[key]=n,span,h
    need(len(timing)==len(gaps)==40,'rates')
    saved=0
    for form in ('scalar','vector'):
        long_gap=6 if form=='scalar' else 13
        long_hist={0:48,1:47} if form=='scalar' else {4:95}
        for op,delay in zip(OPS,(2,3,4,long_gap,long_gap)):
            for late in range(2):
                d=2 if late and op=='acc' else delay
                need(timing[late,form,op,'chain']==(32,1+31*d,{d:31}),'recurrence')
                n,span,h=timing[late,form,op,'rotating']
                expected=long_hist if op in ('div','sqrt') else {0:80,1:15}
                need(n==96 and h==expected,'independent operations')
            saved+=timing[0,form,op,'chain'][1]-timing[1,form,op,'chain'][1]
    need(saved==124,'combined savings')
    for mode,target in zip(MODES,((3133,3009),(6532,6367))):
        need(tuple(int(totals['delta-rates',mode,i]['cycles']) for i in range(2))==target,
             'whole guest')
    groups={}
    for r in flags:
        g=groups.setdefault((r['memory'],int(r['late'])),{})
        f=int(r['flags'])
        need(f not in g and 0<=f<=31 and int(r['count'])>0,'flag entry')
        g[f]=int(r['count'])
    need(set(groups)=={(m,i) for m in MODES for i in range(2)},'flag modes')
    for g in groups.values():
        need(g==groups['direct',0] and len(g)==13 and sum(g.values())==5*16*15,
             'rounding observations')
    return timing


def table(timing):
    rows=[r'\begin{tabular}{@{}lrrrr@{}}\hline',
          r' & \multicolumn{2}{c}{96 rotating} & \multicolumn{2}{c}{32 dependent}\\',
          r'Operation & Scalar & Packed & Scalar & Packed\\ \hline']
    for op,label in zip(OPS,('Add','Multiply','Fused multiply-add','Divide','Square root')):
        values=[]
        for pattern in ('rotating','chain'):
            for form in ('scalar','vector'):
                a,b=(timing[i,form,op,pattern][1] for i in range(2))
                values.append(str(a) if a==b else '$'+str(a)+r'\to '+str(b)+'$')
        rows.append(' & '.join([label]+values)+r'\\')
    return '\n'.join(rows+[r'\hline\end{tabular}',''])


def verify(write=False):
    t=table(check(*(read(n) for n in HASH)))
    path=ROOT/'panels.tex'
    if write:
        path.write_text(t)
    need(path.read_text()==t,'regenerate table')
    print('Delta10 checked 16 runs, 40 intervals and four flag histograms.')


if __name__=='__main__':
    verify('--write' in sys.argv)
