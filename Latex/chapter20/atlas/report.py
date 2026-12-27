"""Cross-check full streams, required exceptions and the timer-visible prefix."""
from pathlib import Path
import csv
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from atlas.collect import PROGRAMS, need


def read(name):
    with (ROOT/(name+'.csv')).open(newline='') as f:
        return list(csv.DictReader(f))


# Hex PC, cause and trap value, in order. Two fields for revoke and Sv48.
EXPECTED = {
    'sv48': (221,'80000234/d/1000000000000|200000001008/d/100000000000'),
    'atlas-alias': (4056,'3000000000b8/f/100000001018'),
    'atlas-remap': (1024,'80000154/f/40000008'),
    'atlas-pmp': (388,'800000b8/5/80042200'),
    'atlas-tor': (390,'800000c0/5/80042200'),
    'atlas-revoke': (405,'800000cc/9/0|800000d4/5/80042200'),
}


def check_access(rows):
    need(len(rows)==24, 'grid')
    for name in PROGRAMS:
        subset = [r for r in rows if r['program']==name]
        need([(r['mode'],r['wait']) for r in subset]==
             [(m,w) for m in ('direct','terrace') for w in ('0','5')], 'memory coverage')
        for key in ('events','elf'):
            need(len({r[key] for r in subset})==1,(key,name))
        for r in subset:
            need((int(r['retired']),r['faults'])==EXPECTED[name], 'architectural mismatch')
            for priv in ('U','S'):
                n,k,m = [int(r[key]) for key in (priv.lower(),'active'+priv,'peak'+priv)]
                need(0<=m<=10 and 0<=k<=int(r['cycles']) and
                     (n==k==m==0 or (k>0 and k+m-1<=n<=k*m)), 'occupancy')
            need(int(r['u'])+int(r['s'])<=int(r['retired']), 'translation scope')
            if name in ('atlas-pmp','atlas-tor'):
                need(int(r['peakS'])>1 and r['reads']==r['writes']=='0','partial page')
            if name=='atlas-revoke':
                need(int(r['reads'])>0 and int(r['peakS'])>1, 'revoke warmup')
            if name in ('atlas-alias','atlas-remap'):
                need(int(r['peakU' if name=='atlas-alias' else 'peakS'])>1 and
                     min(int(r[k]) for k in ('reads','writes'))>100,'wide memory')
        yield subset[-1]


def check_timer(rows):
    need([r['wait'] for r in rows]==['0','5'], 'timer coverage')
    for r,cut in zip(rows,(721,76)):
        pc = int(r['pc'],16)
        need(r['faults']==f"{r['pc']}/8000000000000007/0",'interrupt cause')
        need(int(r['prefix'])==cut and pc==0x800000b8+4*cut, 'resume')
        need([int(r[x]) for x in ('x29','x30','x31','x11')]==
             [(cut+2)//3,(cut+1)//3,cut//3,pc], 'visible prefix')


def panels(rows):
    out=[r'\begin{center}\small',r'\begin{tabular}{lrrrrr}\hline',
         r'Guest & Retired & Clocks & Peak U/S & Reads & Writes\\ \hline']
    for r in check_access(rows):
        values=[r['program'].replace('atlas-',''), f"{int(r['retired']):,}",
                f"{int(r['cycles']):,}", r['peakU']+'/'+r['peakS'],r['reads'],r['writes']]
        out.append(' & '.join(values)+r'\\')
    return '\n'.join(out+[r'\hline\end{tabular}',r'\end{center}'])+'\n'


def verify(write=False):
    result = panels(read('access'))
    check_timer(read('prefix'))
    p=ROOT/'panels.tex'
    if write:
        p.write_text(result)
    need(p.read_text()==result,'stale page table')
    print('Atlas10 verified 24 translated cases and two precise timer boundaries.')


if __name__=='__main__':
    verify('--write' in sys.argv)
