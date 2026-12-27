"""Build the shared-arithmetic lab from checked local RTL test directories."""
from collections import Counter
from hashlib import sha256
from itertools import groupby
from pathlib import Path
import csv
import subprocess
import sys


def need(condition, item):
    if not condition:
        raise ValueError(item)


def save(path, rows):
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def record(lines, key):
    line, = [s for s in lines if s.startswith(key)]
    return dict(t.split('=',1) for t in line.split() if '=' in t)


def histogram(gaps):
    return ' '.join(f'{n}x{gap}' for gap,n in sorted(Counter(gaps).items()))


def guest(base, elf, mode):
    lines = base.with_suffix('.log').read_text().splitlines()
    status = record(lines,'shared mode=')
    need(status['exit']==status['visible']=='1',base)
    hart = record(lines,'hart=0 ')
    rows = base.with_suffix('.trace').read_text().splitlines()
    need(len(rows)==int(hart['retired']),base)
    digest = sha256()
    for r in rows:
        digest.update((r.split(' ',1)[1]+'\n').encode())
    promised = 0
    if mode >= 0:
        stats = record(lines,'estuary mode=')
        need(int(stats['mode'])==mode,base)
        promised, other = map(int,stats['late'].split(','))
        need(other==0 and (mode or not promised),base)
    return dict(memory=status['mode'],late=mode,retired=len(rows),
                cycles=hart['cycles'],traps=hart['traps'],promised=promised,
                elf=sha256(elf.read_bytes()).hexdigest(),events=digest.hexdigest()), \
        [line.split() for line in rows]


def scalar(d):
    src = d/'addends.elf'
    nm = subprocess.check_output(['riscv64-unknown-elf-nm',src],text=True)
    symbols = {r[2]:int(r[0],16) for line in nm.splitlines() if len(r:=line.split())==3}
    for wait in (0,5):
        for mode in (0,1):
            job, stream = guest(d/f'acc-{wait}-{mode}',src,mode)
            times = {int(row[3],16):int(row[0]) for row in stream}
            for fmt in ('s','d'):
                for test in ('chain','factor','product'):
                    base = symbols[test+'_'+fmt]
                    steps, spacing = (24,12) if test=='product' else (63,4)
                    gaps = [times[p+4]-times[p] for p in range(base,base+steps*spacing,spacing)]
                    yield dict(precision=fmt,role=test,gaps=histogram(gaps),**job)


def bursts(stream, mode):
    def fp(r):
        return int(r[4],16)&0x707f==0x1057
    runs = [list(g) for valid,g in groupby(stream,fp) if valid]
    runs = [g for g in runs if len(g) in (32,96)]
    need(len(runs)==22,'burst count')
    names = ['add','mul','acc24','acc6','div','sqrt','add','mul','acc','div','sqrt']
    opcode = dict(add=0,mul=36,acc24=44,acc6=44,acc=44,div=32,sqrt=19)
    for i,group in enumerate(runs):
        fmt = 'sd'[i//11]
        name = names[i%11]
        n = len(group)
        need(all(int(r[4],16)>>26==opcode[name] for r in group),(fmt,name))
        need(n==(96 if i%11<6 else 32),(fmt,name,n))
        cycles = [int(r[0]) for r in group]
        yield dict(precision=fmt,op=name,late=mode,retired=n,first=cycles[0],last=cycles[-1],
                   span=cycles[-1]-cycles[0]+1,
                   gaps=histogram([b-a for a,b in zip(cycles,cycles[1:])]))


def collect(root,out):
    out.mkdir(exist_ok=True,parents=True)
    data = (root/'shoal/rates/rates.csv').read_bytes()
    (out/'rates.csv').write_bytes(data)
    save(out/'addend.csv',list(scalar(root/'estuary/acc')))
    cases, timings = [], []
    for core, mode in [('inlet',-1),('estuary',0),('estuary',1)]:
        d = root/core/f'vector-{max(mode,0)}'
        for case in ('inlet','inlet-disabled','inlet-restart','inlet-rates'):
            for memory in ('direct','terrace'):
                base = d/f'{case}-{memory}'
                job,stream = guest(base,d/(case+'.elf'),mode)
                need(job['memory']==memory,base)
                writes = sha256()
                grants = []
                count = 0
                for line in base.with_suffix('.vectors').read_text().splitlines():
                    op,tick,*values = line.split()
                    if op=='R':
                        need(len(values[-1])==32,base)
                        writes.update((' '.join(values)+'\n').encode())
                        count+=1
                    else:
                        need(op=='G',base)
                        v,f = map(int,values)
                        need(0<=v and 0<=f and v+f<=6,base)
                        grants.append((v,f))
                peak=max((v for v,_ in grants),default=0)
                mixed=sum(v>0 and f>0 for v,f in grants)
                cases.append(dict(core=core,test=case,**job,writes=count,peak=peak,
                                  mixed=mixed,results=writes.hexdigest()))
                if case=='inlet-rates' and memory=='direct' and mode>=0:
                    timings.extend(bursts(stream,mode))
    save(out/'vector.csv',cases)
    save(out/'bursts.csv',timings)


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('collect.py RUNS OUT')
    collect(*map(Path,sys.argv[1:]))
