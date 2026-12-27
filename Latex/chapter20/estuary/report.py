"""Check the measured scalar and vector retirement intervals, retaining outliers."""
from pathlib import Path
import csv
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from estuary.collect import need


def read(name):
    with (ROOT/(name+'.csv')).open(newline='') as f:
        return list(csv.DictReader(f))


def index(rows,*keys):
    idx={tuple(r[k] for k in keys):r for r in rows}
    need(len(idx)==len(rows),keys)
    return idx


def same(rows,keys):
    for key in keys:
        need(len({r[key] for r in rows})==1,key)


def scalar(rows):
    idx=index(rows,'operation')
    need(len(idx)==32,'original rates')
    for form in 'sd':
        for op in ('add','sub','mul','madd','msub','nmadd','nmsub','div','sqrt'):
            r=idx[f'f{op}.{form}',]
            root=op in ('div','sqrt')
            delay=(8 if form=='s' else 13) if root else dict(add=2,sub=2,mul=3).get(op,4)
            width=2 if root else 6
            need(int(r['ops_per_group'])==width and int(r['full_groups'])==64 and
                 int(r['independent_span'])==64 and float(r['independent_rate'])==width and
                 r['group_gaps']=='63x1' and r['chain_gaps']==f'63x{delay}',(op,form))
    return idx


def addends(rows):
    same(rows,['events','elf','retired'])
    idx=index(rows,'memory','precision','role','late')
    need(len(idx)==24 and rows[0]['retired']=='534','scalar test')
    for memory in ('direct','terrace'):
        for form in 'sd':
            for role in ('chain','factor','product'):
                for mode in ('0','1'):
                    r=idx[memory,form,role,mode]
                    expected='24x4' if role=='product' else '63x4'
                    if mode=='1':
                        if role=='product':
                            expected='24x3'
                        if role=='chain':
                            expected='62x2 1x36' if (form,memory)==('s','terrace') else '63x2'
                    need(r['gaps']==expected and (int(r['promised'])>0)==(mode=='1'),r)
        for mode in ('0','1'):
            same([r for r in rows if r['memory']==memory and r['late']==mode],
                 ['cycles','promised','traps'])
    return idx


def vector(rows):
    idx=index(rows,'core','test','memory','late')
    need(len(idx)==24,'vector test')
    for name,writes,traps in [('inlet',44,0),('inlet-disabled',2,4),
                              ('inlet-restart',2,2),('inlet-rates',1386,0)]:
        for core,modes in [('inlet',('-1',)),('estuary',('0','1'))]:
            group=[idx[core,name,mem,m] for mem in ('direct','terrace') for m in modes]
            same(group,['elf','retired','writes','events','results','traps'])
            for r in group:
                need(int(r['traps'])==traps,'missing trap')
                if name=='inlet-rates':
                    need(int(r['peak'])==6 and int(r['mixed'])>0,'shared capacity')
                    need(int(r['writes'])==(1626 if core=='estuary' else 1386),'rate versions')
                else:
                    need(int(r['writes'])==writes,'vector results')
        if name!='inlet-rates':
            same([r for r in rows if r['test']==name],['elf','events','results'])
    return idx


def bursts(rows):
    idx=index(rows,'precision','op','late','retired')
    need(len(idx)==44,'two formats, two settings and eleven probes')
    for form in 'sd':
        for m in ('0','1'):
            for op in ('add','mul','acc','div','sqrt'):
                r=idx[form,op,m,'32']
                gap=dict(add=2,mul=3,acc=4-2*int(m)).get(op,11 if form=='s' else 14)
                need(r['gaps']==f'31x{gap}' and int(r['span'])==31*gap+1,op)
            for op in ('add','mul','acc24','acc6','div','sqrt'):
                r=idx[form,op,m,'96']
                if op in ('div','sqrt'):
                    gap=2 if form=='s' else 1
                    expected=f'95x{gap}'
                    length=95*gap+1
                else:
                    gap=4-2*int(m) if op=='acc6' else 1
                    expected=f'80x0 15x{gap}'
                    length=15*gap+1
                need(r['gaps']==expected and int(r['span'])==length,op)
    for row in rows:
        need(int(row['last'])-int(row['first'])+1==int(row['span']),'inclusive span')
    return idx


def panel(a,v):
    lines=[r'\begin{center}\small',r'\begin{tabular}{llrrrr}\hline',
           r'Guest & Memory & Retired & Off & Late & Saved\\ \hline']
    for mem,label in [('direct','Direct'),('terrace','Cache')]:
        for name in ('Scalar','Vector'):
            def row(m):
                return (a[mem,'s','chain',m] if name=='Scalar' else
                        v['estuary','inlet-rates',mem,m])
            off,on=row('0'),row('1')
            x,y=int(off['cycles']),int(on['cycles'])
            lines.append(f"{name} & {label} & {int(on['retired']):,} & {x:,} & {y:,} & {x-y:,}"+r'\\')
    return '\n'.join(lines+[r'\hline\end{tabular}',r'\end{center}'])+'\n'


def verify(write=False):
    scalar(read('rates'))
    bursts(read('bursts'))
    out=panel(addends(read('addend')),vector(read('vector')))
    p=ROOT/'panels.tex'
    if write:
        p.write_text(out)
    need(p.read_text()==out,'table')
    print('Verified scalar gaps, 24 operand groups, 24 vector runs and 44 direct bursts.')


if __name__=='__main__':
    verify('--write' in sys.argv)
