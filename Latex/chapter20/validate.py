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


def boundaries():
    maps = {r['name']:r for r in read('mapping.csv') if r['r2r_ps']}
    if len(maps)!=11:
        raise ValueError('expected 11 mapped designs')
    seen = set()
    for r in read('interfaces.csv'):
        n, k = r['name'],r['boundary']
        check(k in ('inputs','outputs','through') and (n,k) not in seen, r)
        check(0<float(r['period_ps'])<=float(maps[n]['all_ps'])+0.001, r)
        check(r['launch'] and r['capture'], r)
        seen.add((n,k))
    check(len(seen)==3*len(maps),'interfaces')
    print('11 mapped designs with three separate port boundaries')


def architecture():
    rows = read('signatures.csv')
    check(len(rows)==len({x['bucket'] for x in rows})==12,'buckets')
    check(sum(int(x['programs']) for x in rows)==1272,'historical ACT3 total')
    for x in rows:
        check(int(x['programs'])>0 and x['sail']==x['programs'],x['bucket'])
        check(re.fullmatch('[0-9a-f]{64}',x['corpus_sha256']),x['bucket'])
        for col,value in x.items():
            if col.endswith(('_0','_5')):
                skip=x['bucket']=='rv64i_m_vm_sv39' and col.split('_')[0] not in ('Guarded','Protected')
                check(value==('' if skip else x['programs']),(col,x['bucket']))
    for n in ('Protected','Guarded','W320','Six','Flight','Paired','Split'):
        total=1272 if n in ('Protected','Guarded') else 1236
        for w in (0,5):
            check(sum(int(x[f'{n}_{w}'] or 0) for x in rows)==total,(n,w))
    print('1,272 matching Sail signatures, seven named RTL presets at each wait')


def platform():
    data = read('systems.csv')
    fw,images = set(),{}
    expected = {'Control': (151113925,56590409,60365169),
                'Spatial': (132072559,56631148,59321383),
                'Protected': (165183442,61996673,65898953),
                'GuardedTwin': (157209606,65118359,67118008)}
    check(len(data)==4 and {r['machine'] for r in data}==
          {'Control','Protected','Spatial','GuardedTwin'},'boot runs')
    for r in data:
        machine=r['machine']
        check(r['tick']=='4' and tuple(int(r[k]) for k in
              ('cycles','retired0','retired1'))==expected[machine],machine)
        if machine=='GuardedTwin':
            check((r['mixed_issue'],r['eight_issue'],r['fast_fp'])==('914202','6954','0'),machine)
        if machine=='Spatial':
            check((r['mixed_issue'],r['eight_issue'])==('1085213','14583'),machine)
        check(all(int(r[k])>0 for k in ('retired0','retired1','traps0','traps1')),machine)
        spatial = machine in ('Spatial','GuardedTwin')
        check(bool(r['mixed_issue'])==bool(r['eight_issue'])==spatial,machine)
        if spatial:
            check(0<int(r['eight_issue'])<=int(r['mixed_issue'])<=int(r['cycles']),machine)
        check(re.fullmatch('[0-9a-f]{40}',r['hardware']),machine)
        for k,v in r.items():
            if k.endswith('_sha256'):
                check(re.fullmatch('[0-9a-f]{64}',v),(machine,k))
        fw.add((r['firmware_sha256'],r['kernel_sha256']))
        pair = (r['dtb_sha256'],r['initrd_sha256'])
        check(images.setdefault(r['workload'],pair)==pair,machine)
    check(len(fw)==1 and set(images)=={'basic','extended'} and
          images['basic'][1]!=images['extended'][1], 'boot images')
    print('Four two-hart boots, two paired images')
    corrected = read('crest/boots.csv')
    check([r['workload'] for r in corrected]==['basic','extended'],'both initrds')
    for r in corrected:
        kind = r['workload']
        check(r['hardware']=='5fd3a9fe78d34df928ba21171391d3d8d44d5488' and
              r['tick']=='4' and r['machine']=='Protected',kind)
        check((r['firmware_sha256'],r['kernel_sha256']) in fw and
              (r['dtb_sha256'],r['initrd_sha256'])==images[kind], 'identical system inputs')
        check(all(int(r[k])>0 for k in ('cycles','retired0','retired1','traps0','traps1')) and
              not r['mixed_issue'] and not r['eight_issue'], 'protected endpoints')
        check(int(r['cycles'])=={'basic':151387400,'extended':165183442}[kind],
              'protected SEIP clocks')
        if kind=='extended':
            previous = next(v for v in data if v['machine']=='Protected')
            check(all(r[k]==v for k,v in previous.items() if k!='hardware'),
                  'identical extended system counters')
        print('Protected SEIP',kind,r['cycles'],'clocks')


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
                check(isclose(float(t['all_mapped_us'])*1e6,
                              int(r['cycles'])*float(maps[n]['all_ps']), abs_tol=0.01), (n,p))
                us += float(t['mapped_us'])
            else:
                check(not t['mapped_us'] and not t['all_mapped_us'] and not t['vs_control'], (n,p))
        s = summary[n]
        check(int(s['retired'])==ret==54836398 and int(s['cycles'])==cycles, n)
        check(abs(float(s['ipc'])-ret/cycles)<5.1e-9, n)
        check(abs(float(s['mapped_ms'] or 0)*1000-us)<1e-5, (n,'suite time'))
        if s['period_ps']:
            for field,ps in [('r2r_mhz','period_ps'),('all_mhz','all_ps')]:
                check(abs(float(s[field])-1e6/float(s[ps]))<5.1e-9, (n,field))
            check(abs(float(s['all_mapped_ms'])-float(s['all_ps'])*cycles/1e9)<5.1e-9,n)
            check(all(maps[n][col] for col in ['start','end','all_start','all_end']),n)
    for p,r in rows['W160'].items():
        check(rows['W320'][p]['cycles']==rows['W640'][p]['cycles']==r['cycles'], p)
        check(rows['Guarded'][p]['cycles']==rows['Flight'][p]['cycles'],p)
        check(int(rows['Split'][p]['cycles'])>int(rows['Paired'][p]['cycles']),p)
        for k in ('loads','stores','hit','forward','l2','fills','stalls'):
            check(rows['Cache'][p][k]==rows['ReadPair'][p][k],(p,k))
    saved = {p:int(r['cycles'])-int(rows['ReadPair'][p]['cycles']) for p,r in rows['Cache'].items()}
    check(sum(saved.values())==304854 and sum(v>0 for v in saved.values())==15 and
          min(saved.values())==0 and max(saved.values())==saved['nettle-aes']==82031,'port delta')
    for n,k,v in [('W160','robFull',822759),('W320','robFull',0),('W320','iqFull',14917635),
                  ('W320','lsqFull',233783),('W320','corrections',1193134),
                  ('Flight','corrections',1180146),('Paired','corrections',1165221),
                  ('Paired','paired',222871),('Split','checked',18317125),
                  ('Split','learned',15582457),('Split','discard',2901793),('Split','stale',343387),
                  ('Split','corrections',1178406),('Split','paired',224217),
                  ('ReadPair','secondaryHits',594322),('Cache','stalls',42199325),
                  ('Cache','loads',9087397),('Cache','stores',3887598),('Cache','l2',295),
                  ('Cache','fills',2141172)]:
        check(sum(int(r[k]) for r in rows[n].values())==v,(n,k))
    check(int(rows['Control']['coremark']['retired'])==405020,'LP64 port')
    check(max(int(r['maxRows']) for r in rows['W320'].values())==33, 'rows')
    for n in ('Paired','Split'):
        check(int(rows[n]['minver']['precise'])==146339, (n,'minver handoffs'))
    for program,checks,misses,stale,extra in [
        ('fir',6846,33,2,101), ('coremark',170272,12135,3801,11240),
        ('minver',205780,15647,4453,183642), ('nsichneu',1397282,831681,1,158991),
        ('cubic',2181967,304756,123300,464379)]:
        r=rows['Split'][program]
        check((int(r['checked']),int(r['discard']),int(r['stale']))==(checks,misses,stale),program)
        check(int(r['cycles'])-int(rows['Paired'][program]['cycles'])==extra,program)
    for f,n in [('paths.csv','W320'),('paths-six.csv','Six'),
                ('paths-flight.csv','Flight'),('paths-paired.csv','Paired'),
                ('paths-split.csv','Split'),('paths-guarded.csv','Guarded')]:
        if not (base/f).exists() and not maps[n]['r2r_ps']:
            continue
        periods = []
        for r in read(f):
            ps = float(r['period_ps'])
            check(abs(sum(float(r[k]) for k in ('cq_ps','logic_ps','setup_ps'))-ps)<0.001,r)
            periods.append(ps)
        check(max(periods)==float(maps[n]['r2r_ps']), (n,'max period'))
    print(f'{len(rows)} designs, {len(times)} program runs, {ret:,} retirements per design')


def rates():
    base_gaps = {
        'add': (8,1,1), 'mul mulh mulhsu mulhu mulw': (2,1,5),
        'div divu rem remu': (2,65,65), 'divw divuw remw remuw': (2,33,33),
    }
    expected = {op:params for names,params in base_gaps.items() for op in names.split()}
    for fmt,interval in [('s',34),('d',63)]:
        for op in 'fadd fsub fmul fmadd fmsub fnmadd fnmsub'.split():
            expected[f'{op}.{fmt}'] = (6,1,8)
        for op in ('fdiv','fsqrt'):
            expected[f'{op}.{fmt}'] = (1,interval,interval)
    hashes = {}
    for name in ('flight','split'):
        data = read('rates-'+name+'.csv')
        check(len(data)==len(expected) and {r['operation'] for r in data}==set(expected), name)
        check(sum(int(r['matched']) for r in data)==17288,name)
        for r in data:
            op = r['operation']
            n,g,d = expected[op]
            check(re.fullmatch('[0-9a-f]{64}',r['elf_sha256']) and
                  hashes.setdefault(op,r['elf_sha256'])==r['elf_sha256'],op)
            if n==1 and name=='split':
                g += 1
                d += 1
            check((int(r['ops_per_group']),int(r['full_groups']))==(n,64), (name,op))
            check(r['group_gaps']==f'63x{g}' and r['chain_gaps']==f'63x{d}', (name,op))
            check(int(r['independent_span'])==63*g+1 and
                  abs(float(r['independent_rate'])-n/g)<5.1e-9, (name,op))
    units = read('units.csv')
    check(len(units)==6,'standalone units')
    for row in units:
        check(float(row['area_um2'])>0 and int(row['cells'])>0 and int(row['scope_info'])>=0,row)
        check(bool(row['r2r_ps'])==(row['name']!='IntegerLane'),row)
        check(float(row['all_ps']) >= float(row['r2r_ps'] or 0),row)
        check(re.fullmatch('[0-9a-f]{64}',row['netlist_sha256']),row)
    print('32 arithmetic streams per design, 17,288 retirements each, six mapped units')


def ports():
    cases = {}
    for r in read('ports.csv'):
        k = (r['preset'],int(r['stride']),int(r['beat']),int(r['wait']))
        check(k not in cases and int(r['retired'])==1667,k)
        cases[k] = {field:int(value) for field,value in r.items() if field!='preset'}
    check(len(cases)==24,'port sweep size')
    for stride in (32,64):
        for beat,wait in [(1,0),(8,0),(8,5)]:
            key = stride,beat,wait
            ctl = cases[('Control',)+key]
            pair = cases[('ReadPair',)+key]
            check(cases[('OneRecord',)+key]['cycles']==ctl['cycles'],key)
            check(cases[('FourBanks',)+key]['cycles']-4096 == cases['Control',64,beat,wait]['cycles'],key)
            if stride==64:
                check(pair['secondary']==382 and not ctl['full'], key)
                check((ctl['cycles'],pair['cycles'])=={
                    (1,0):(4825,4469),(8,0):(5843,5843),(8,5):(6632,6632)}[beat,wait],key)
    check(cases['ReadPair',64,1,0]['longest']==64 and cases['ReadPair',64,1,0]['full']==191,'port run')
    print('24 matched cache cases, 1,667 retirements per run')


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


def litmus(herd, crest=False, terrace=False, confluence=False, fold=False, grove=False, reach=None):
    database = herd.read_text() if herd else None
    runs, seen, counts = set(),set(),{}
    expected = {('spike',0)} | {(n,w) for n in ('Protected','Spatial','Twin','GuardedTwin','ReadPairTwin') for w in (0,1,5,11)}
    label, ledger, distinct = 'Earlier systems', 'litmus.csv', 70
    if crest:
        label, ledger, distinct = 'Crest Twin', 'crest/litmus.csv', 54
        expected = {('spike',0)} | {('VSpatial',w) for w in (0,1,5,11)}
    if terrace:
        label, ledger, distinct = 'Terrace pair', 'terrace/litmus.csv', 72
        expected = {('spike',0)} | {('VSummitHart',w) for w in (0,1,5,11)}
    if confluence:
        label, ledger, distinct = 'Confluence', 'confluence/litmus.csv', 63
        expected = {('spike',0)} | {('VConfluence',w) for w in (0,1,5,11)}
    if reach is not None:
        check(reach in (8,10),'Reach width')
        label, ledger = f'Reach{reach}', f'reach/litmus{reach}.csv'
        distinct = {8:69,10:66}[reach]
        expected = {('spike',0)} | {('VConfluence',w) for w in (0,1,5,11)}
    if grove:
        label, ledger, distinct = 'Grove8', 'grove/litmus.csv', 62
        expected = {('spike',0)} | {('VConfluence',w) for w in (0,1,5,11)}
    if fold:
        label, ledger, distinct = 'Fold8', 'fold/litmus.csv', 62
        expected = {('spike',0)} | {('VConfluence',w) for w in (0,1,5,11)}
    allowed = {}
    for r in read(ledger):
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
    check(len(seen)==distinct and sum(counts.values())==130,'distinct outcomes')
    print(f'{label}: {len(runs)-36} RTL outcomes and 36 Spike outcomes, {len(seen)}/130 RTL pairs observed')
    print('Model membership checked' if database else 'Use --herd for an independent membership check')


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('--herd',type=Path)
    args = p.parse_args()
    workloads()
    boundaries()
    architecture()
    platform()
    rates()
    ports()
    scaling()
    litmus(args.herd)
    litmus(args.herd, crest=True)
    from crest.report import verify as verify_crest
    verify_crest()
    litmus(args.herd, terrace=True)
    from terrace.report import verify as verify_terrace
    verify_terrace()
    litmus(args.herd, confluence=True)
    from confluence.report import verify as verify_confluence
    verify_confluence()
    from relay.report import verify as verify_relay
    verify_relay()
    litmus(args.herd, fold=True)
    from fold.report import verify as verify_fold
    verify_fold()
    litmus(args.herd, grove=True)
    from grove.report import verify as verify_grove
    verify_grove()
    for width in (8,10):
        litmus(args.herd, reach=width)
    from reach.report import verify as verify_reach
    verify_reach()
    from sv48.report import verify as verify_sv48
    verify_sv48()
    from weave.report import verify as verify_weave
    verify_weave()
    from tide.report import verify as verify_tide
    verify_tide()
    from brook.report import verify as verify_brook
    verify_brook()
    from atlas.report import verify as verify_atlas
    verify_atlas()
    from estuary.report import verify as verify_estuary
    verify_estuary()
    from basin.report import verify as verify_basin
    verify_basin()
    from rapids.report import verify as verify_rapids
    verify_rapids()
    from bypass.report import verify as verify_bypass
    verify_bypass()
    from delta.report import verify as verify_delta
    verify_delta()
    from cove.report import verify as verify_cove
    verify_cove()
    from harbor.report import verify as verify_harbor
    verify_harbor()
    from suite.report import verify as verify_suite
    verify_suite()
    from fjord.report import verify as verify_fjord
    verify_fjord()
    from cairn.report import verify as verify_cairn
    verify_cairn()
    from intervals.report import verify as verify_intervals
    verify_intervals()
    from blocks.report import verify as verify_blocks
    verify_blocks()
    from guests.report import verify as verify_guests
    from guests.steps import verify as verify_steps
    verify_guests()
    verify_steps()
    from pooled.report import verify as verify_pooled
    verify_pooled()
