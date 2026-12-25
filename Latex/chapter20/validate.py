"""Recheck published Chapter 20 aggregates and worked examples without simulation."""
from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path
from math import isclose
import re
import csv


base = Path(__file__).resolve().parent


def read(filename):
    with (base/filename).open() as f:
        return list(csv.DictReader(f))


def check(ok, key):
    if not ok:
        raise ValueError(key)


def workloads():
    rows = defaultdict(dict)
    for r in read('runs.csv'):
        n, p = r['name'], r['program']
        check(p not in rows[n], (n,p,'duplicate'))
        rows[n][p] = r
        for k, v in r.items():
            if not k.endswith('_hist') or not v:
                continue
            values = [int(x) for x in v.split()]
            check(min(values)>=0 and sum(values)==int(r['cycles']), (n,p,k))
            if k=='retire_hist':
                check(sum(i*x for i,x in enumerate(values))==int(r['retired']), (n,p,k))
    times = {(r['name'],r['program']):r for r in read('times.csv')}
    maps = {m['name']:m for m in read('mapping.csv')}
    summary = {s['name']:s for s in read('summary.csv')}
    check(len(times)==22*len(rows) and maps.keys()==rows.keys()==summary.keys(), 'cohorts')
    check(len(rows['Control'])==22, 'programs')
    for n, programs in rows.items():
        check(programs.keys()==rows['Control'].keys(), n)
        check(re.fullmatch('[0-9a-f]{40}',maps[n]['revision']), n)
        cycles, ret, us = 0, 0, 0.0
        for p,r in programs.items():
            origin = rows['Control'][p]
            check((r['elf_sha256'],r['retired'])==(origin['elf_sha256'],origin['retired']), (n,p))
            check(re.fullmatch('[0-9a-f]{64}',r['elf_sha256']), (n,p))
            cycles += int(r['cycles'])
            ret += int(r['retired'])
            t = times[n,p]
            check((t['retired'],t['cycles'])==(r['retired'],r['cycles']), (n,p))
            period = maps[n]['r2r_ps']
            if period:
                check(float(maps[n]['all_ps']) >= float(period)>0 and float(maps[n]['area_um2'])>0, n)
                check(isclose(float(t['mapped_us'])*1e6, int(r['cycles'])*float(period),abs_tol=0.01), (n,p))
                us += float(t['mapped_us'])
            else:
                check(not t['mapped_us'] and not t['vs_control'], (n,p))
        s = summary[n]
        check(int(s['retired'])==ret==54836398 and int(s['cycles'])==cycles, n)
        check(abs(float(s['ipc'])-ret/cycles)<5.1e-9, n)
        check(abs(float(s['mapped_ms'] or 0)*1000-us)<1e-5, (n,'suite time'))
    for p,r in rows['W160'].items():
        check(rows['W320'][p]['cycles']==rows['W640'][p]['cycles']==r['cycles'], p)
    for n,k,v in [('W160','robFull',822759),('W320','robFull',0),('W320','iqFull',14917635),
                  ('W320','lsqFull',233783),('W320','corrections',1193134),
                  ('Flight','corrections',1180146),('Paired','corrections',1165221),
                  ('Paired','paired',222871)]:
        check(sum(int(r[k]) for r in rows[n].values())==v,(n,k))
    check(int(rows['Control']['coremark']['retired'])==405020,'LP64 port')
    check(max(int(r['maxRows']) for r in rows['W320'].values())==33, 'rows')
    for f,n in [('paths.csv','W320'),('paths-six.csv','Six')]:
        if f=='paths-six.csv' and not (base/f).exists():
            continue
        periods = []
        for r in read(f):
            ps = float(r['period_ps'])
            check(abs(sum(float(r[k]) for k in ('cq_ps','logic_ps','setup_ps'))-ps)<0.001,r)
            periods.append(ps)
        check(max(periods)==float(maps[n]['r2r_ps']), (n,'max period'))
    print(f'{len(rows)} designs, {len(times)} program runs, {ret:,} retirements per design')


def scaling():
    a = read('scaling.csv')
    check(len(a)==6,'scale rows')
    exact = sum((i+1)*(2*i+1) for i in range(16384))
    for r in a:
        check(int(r['answer'])==exact and int(r['dots'])==16384,'dot')
        check((int(r['mixed'])>0)==(r['harts']=='2'),r)
    cycles = {(int(r['beat']),int(r['wait']),int(r['harts'])):int(r['cycles']) for r in a}
    for b,w,expected in [(1,0,1.281),(8,0,1.130),(8,5,1.102)]:
        check(round(cycles[b,w,1]/cycles[b,w,2],3)==expected, (b,w))
    print(f'6 scaling runs, total dot product {exact:,}')


def litmus(herd):
    database = herd.read_text() if herd else None
    runs, seen, counts = set(),set(),{}
    expected = {('spike',0)} | {(n,w) for n in ('Protected','Spatial','Twin') for w in (0,1,5,11)}
    allowed = {}
    for r in read('litmus.csv'):
        n,impl = r['test'],r['implementation']
        key = impl,int(r['wait_bound'])
        check(key in expected and (n,key) not in runs, (n,key))
        runs.add((n,key))
        check(counts.setdefault(n,int(r['herd_states']))==int(r['herd_states']),n)
        obs = frozenset(r['observed'].split())
        check(len(obs)==2,n)
        if impl!='spike':
            seen.add((n,obs))
        if database:
            if n not in allowed:
                hit = re.search(r'^Test '+re.escape(n)+r' Allowed\nStates (\d+)\n(.*?)\n(?:Ok|No|Witnesses)',
                                database,re.M|re.S)
                check(hit and int(hit[1])==counts[n],n)
                allowed[n] = {frozenset(s.replace(';','').split()) for s in hit[2].splitlines()}
                check(len(allowed[n])==counts[n],n)
            check(obs in allowed[n], (n,obs))
    check(len(counts)==36 and len(runs)==36*len(expected), 'schedule count')
    check(len(seen)==70 and sum(counts.values())==130,'distinct outcomes')
    print('432 RTL outcomes and 36 Spike outcomes, 70/130 RTL pairs observed')
    print('Model membership checked' if database else 'Use --herd for an independent membership check')


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('--herd',type=Path)
    args = p.parse_args()
    workloads()
    scaling()
    litmus(args.herd)
