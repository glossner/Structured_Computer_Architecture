"""Check linked window limits and two independent queue interventions."""
from pathlib import Path
from itertools import product
import csv
import sys

ROOT=Path(__file__).resolve().parent
PROGRAMS={'coremark':405020,'fir':36696}
METERS=('live','unfinished','controls','loads','stores')


def read():
    with (ROOT/'capacity.csv').open(newline='') as f:
        return list(csv.DictReader(f))


def need(test,message):
    if not test:
        raise ValueError(message)


def check(rows):
    index={(r['program'],r['case']):r for r in rows}
    need(len(index)==len(rows)==28,'duplicate or missing jobs')
    for p,n in PROGRAMS.items():
        group=[r for r in rows if r['program']==p]
        need(len({r['elf'] for r in group})==1 and all(int(r['retired'])==n for r in group),p)
        base,matched=index[p,'base'],index[p,'previous']
        need(all(base[k]==matched[k] for k in (*METERS,'cycles')),'physical control')
        cases={}
        for r in group:
            if r['case']=='base':
                need(all(r[m+'_'+k]=='' for k in ('sum','peak','full') for m in METERS),
                     'invented occupancy')
                continue
            n,i,c,l,s=caps=tuple(int(r[m]) for m in METERS)
            need(caps not in cases,'duplicate budget')
            cases[caps]=r
            t=int(r['cycles'])
            for key,cap in zip(METERS,caps):
                total,full,peak=(int(r[key+'_'+k]) for k in ('sum','full','peak'))
                need(0<peak<=cap and peak<=total<=peak*t and 0<=full<=t and
                     (full>0)==(peak==cap) and full*cap<=total<=full*cap+(t-full)*(cap-1),key)
            need(0<int(r['controls_peak'])<=int(r['live_peak'])<=n,'control bound')
        grid={(n,n,n,l,s) for n,l,s in product([128,160],[64,96],[32,64])}
        extra={(64,64,64,32,16),(160,128,160,96,64),(160,80,160,96,64),
               (160,160,64,96,64),(160,160,32,96,64)}
        need(set(cases)==grid|extra,'factorial coverage')
        for caps,r in cases.items():
            n,i,c,l,s=caps
            expected={(128,128,128,64,32):'previous',(160,160,160,96,64):'wide',
                      (64,64,64,32,16):'small'}.get(caps,
                      f'cap-{n}-{l}-{s}' if n==i==c else f'credits-{i}-{c}')
            need(r['case']==expected,'case label')
        for n,s in product((128,160),(32,64)):
            need(cases[n,n,n,64,s]['cycles']==cases[n,n,n,96,s]['cycles'],'load result')
    return index


def panel(index):
    lines=[r'\begin{center}\small',r'\begin{tabular}{lrrrrrrr}\hline',
           r'Control & Live & Wait & Branch & L & S & CoreMark & FIR\\ \hline']
    for name,key in [('Estuary','base'),('Small','small'),('Matched','previous'),
                     ('More live','cap-160-64-32'),('More stores','cap-160-64-64'),
                     ('All','wide'),('Waiting','credits-128-160'),('Waiting','credits-80-160'),
                     ('Branch','credits-160-64'),('Branch','credits-160-32')]:
        values=[index['coremark',key][m] for m in METERS]
        clocks=[format(int(index[p,key]['cycles']),',') for p in PROGRAMS]
        lines.append(' & '.join([name]+values+clocks)+r'\\')
    return '\n'.join(lines+[r'\hline\end{tabular}',r'\end{center}'])+'\n'


def verify(write=False):
    index=check(read())
    expected=panel(index)
    p=ROOT/'panels.tex'
    if write:
        p.write_text(expected)
    need(expected==p.read_text(),'outdated capacity table')
    need(index['fir','cap-160-64-32']['stores_full']=='11680','store counter')
    need([int(index['coremark','wide'][m+'_peak']) for m in METERS]==[160,157,80,95,41],
         'peak observations')
    print('Verified two physical controls, 16 factorial guests and ten other limits.')


if __name__=='__main__':
    verify('--write' in sys.argv)
