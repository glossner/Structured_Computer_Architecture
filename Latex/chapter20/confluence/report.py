"""Verify GU100 identities, slot accounting, hierarchy counters and typeset tables."""
from argparse import ArgumentParser
import csv
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES = ('gzu','gzu-validation')
MODES = ('static','direct','cached')
IMAGES = {
    ('gzu',1):'3a1a389a767aa1c2c658df69d6981faea820c053bde3be05ef2937cbcd03b1e2',
    ('gzu',2):'89ac1d73f85a2537317e39f48200da0c5f93cd7733d9a990c93ae18ca1903acc',
    ('gzu-validation',1):'6e3b7d1d94e85321af433e4814e82daecc9ca28eef70f0a27fe0c8a99bca3e88',
    ('gzu-validation',2):'b5218b79b686ea5dc5ac97c2ca5ecf8725d978fe399047c593b98ffb31d8c274'
}
NAMES = dict(static='Twin, sectors',direct='Shared, direct',cached='Shared, write-back')


def check(ok, what):
    if not ok:
        raise ValueError(what)


def read(name):
    with (ROOT/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


def table(rows, *columns):
    result = {tuple(r[k] for k in columns):r for r in rows}
    check(len(result)==len(rows), 'duplicate records')
    return result


def buckets(text, clocks, total=None):
    bins = [int(x) for x in text.split()]
    check(len(bins)==9 and min(bins)>=0 and sum(bins)==clocks, 'histogram count')
    if total is not None:
        check(sum(i*b for i,b in enumerate(bins))==total, 'histogram total')
    return bins


def rate(row, clocks):
    check(clocks>0 and isclose(float(row['ipc']),int(row['timed'])/clocks,
                               rel_tol=0,abs_tol=5.01e-10),'IPC')


def phases(rows, g):
    for a in rows:
        new, hits, misses, tries, ok, cost, peak = (int(a[k]) for k in
            ('first','tagHit','tagMiss','attempts','accepted','service','longest'))
        check(min(hits,misses,ok,peak)>=0 and new==hits+misses and tries>=new>=ok,
              'first probe or completion')
        check((ok==0 and cost==peak==0) or (ok>0 and ok<=cost<=peak*ok and peak<=cost),
              'service')
    def count(what, *kinds):
        return sum(int(a[what]) for a in rows if not kinds or a['kind'] in kinds)
    if g['mode']=='static':
        check(count('accepted','early','check')==int(g['loads'])==int(g['hit'])+int(g['forward']),
              'sector deliveries')
        check(count('accepted','store')==int(g['stores'])==int(g['backingWrites'])+int(g['pendingStores']),
              'sector write-through')
        check(int(g['clears'])>=int(g['stores']) and int(g['lostL1'])<=6*int(g['clears'])
              and int(g['lostL2'])<=8*int(g['clears']), 'sector invalidation')
        check(count('first','check')>0 and int(g['fills'])>=int(g['l2']), 'sector refills')
    else:
        check(count('first','check')==0, 'unexpected reread')
        check(count('attempts')==int(g['sampled'])<=int(g['dLookup']), 'routed probes')
        check(count('accepted')<=int(g['dAccept']) and count('accepted','store')<=int(g['writes']),
              'slice acceptance')
        check(int(g['dHit'])<=int(g['dLookup']) and int(g['iHit'])<=int(g['iLookup']), 'lookups')
        check(int(g['dAlloc'])>0 and int(g['ramRead'])>0, 'empty hierarchy')
        # A miss may remain in flight at stop. Demand attempts do not
        # include the precise fallback. Never equate tag misses and fills.


def validate(groups, threads, demand):
    keys = ('mode','case','harts')
    runs = table(groups,*keys)
    harts = table(threads,*keys,'hart')
    probes = table(demand,*keys,'h','kind')
    check((len(runs),len(harts),len(probes))==(12,18,36),'record count')
    orig = table(read('../crest/direct'),'core','key')
    twin = table(read('../crest/spatial'),'harts','hart')
    for case in CASES:
        root = orig['crest8',case]
        for mode in MODES:
            for n in (1,2):
                k = mode,case,str(n)
                g = runs[k]
                clocks, span = int(g['cycles']),int(g['makespan'])
                check(g['image']==IMAGES[case,n] and g['source']==root['image'],'input hash')
                check(int(g['timed'])==n*int(root['timed']) and 0<span<=clocks,'job total')
                rate(g,span)
                mixed, full = int(g['mixed']),int(g['all8'])
                check(0<=mixed<=clocks and 0<=full<=clocks and (n==2)==(mixed>0),'sharing')
                retired = list(map(int,g['retired'].split(',')))
                issued = list(map(int,g['issue'].split(',')))
                check(len(retired)==len(issued)==2 and not any(retired[n:]+issued[n:]), 'inactive hart')
                if mode!='static':
                    check(buckets(g['issueTotal'],clocks,sum(issued))[8]==full,'full issue clocks')
                    buckets(g['commitTotal'],clocks,sum(retired))
                else:
                    check((n==2 or full==0) and max(issued+retired)<=4*clocks,'fixed half')
                first, last, requests = [],[],[]
                for h in range(n):
                    member = (*k,str(h))
                    t = harts[member]
                    check(all(t[j]==root[j] for j in ('timed','begin','end'))
                          and int(t['body'])==int(root['retired'])-6, 'Spike bounds')
                    start, end, ticks = (int(t[j]) for j in ('first','last','clocks'))
                    check(0<=start<=end<clocks and end-start+1==ticks,'timer')
                    rate(t,ticks)
                    first.append(start)
                    last.append(end)
                    if mode!='static':
                        issue = buckets(t['issueHist'],clocks,issued[h])
                        retire = buckets(t['retireHist'],clocks,retired[h])
                        buckets(t['noCommitHist'],retire[0])
                        above = int(t['mixedAbove4'])
                        check(0<=above<=min(mixed,sum(issue[5:])) and (n==2)==(above>0),'slot loans')
                        check(0<=int(t['rows'])<=128*clocks and int(t['maxGap'])<clocks, 'occupancy')
                    elif case=='gzu':
                        old = twin[str(n),str(h)]
                        for col, v in old.items():
                            value = g['timed'] if col=='total' else t[col] if col in t else g[col]
                            check(value==v, 'static reproduction '+col)
                    if mode!='direct':
                        requests.extend(probes[(*member,phase)] for phase in ('early','check','store'))
                check(max(last)-min(first)+1==span,'makespan')
                if mode!='direct':
                    phases(requests,g)
    return runs,harts,probes


def check_probes(rows):
    r = table(rows,'test','mode')
    for name in ('burst1','burst2','mixed','cancel'):
        for mode in ('direct','terrace'):
            v = r[name,mode]
            check(v['traps']==('1,0' if name=='mixed' else '0,0'), 'local trap')
            check((int(v['mixed'])>0)==(name!='burst1'), 'mixed issue')
    for h in ('0','1'):
        v = r['lend'+h,'direct']
        check(int(v['issue8_'+h])>1000 and int(v['retire8_'+h])>1000, 'lending')
        check(int(r['mixed','direct']['mixedAbove4_'+h])>0, 'simultaneous lending')
    check(len(r)==10 and int(r['cancel','direct']['redirects_0'])>=32
          and int(r['cancel','direct']['fpMixed'])>0,'directed probes')
    # Direct trials printed in the lending and cancellation worked examples.
    for name, h, ticks, offers, commits in [
            ('burst1','0',1242,1202,1202), ('burst2',None,2457,2405,2403),
            ('lend0','0',3173,1119,1118), ('lend1','1',3177,1120,1120)]:
        v = r[name,'direct']
        check(int(v['cycles'])==ticks and int(v['all8' if h is None else 'issue8_'+h])==offers,
              'worked issue count')
        check(int(v['commit8' if h is None else 'retire8_'+h])==commits,
              'worked retire count')
    check([int(r['mixed','direct']['mixedAbove4_'+h]) for h in ('0','1')]==[11,62]
          and int(r['cancel','direct']['redirects_0'])==105
          and int(r['cancel','direct']['fpMixed'])==144,'worked mixed case')
    return r


def derive(data):
    runs,threads,probes = data
    for case in CASES:
        for mode in MODES:
            for n in (1,2):
                k = mode,case,str(n)
                g = runs[k]
                rows = [threads[(*k,str(h))] for h in range(n)]
                solo = int(runs[mode,case,'1']['makespan'])
                span = int(g['makespan'])
                values = [int(r['clocks']) for r in rows]
                norm = [solo/v for v in values]
                # Same work on each hart. Report individual slowdown and
                # the ratio of normalized progress for the slower/faster.
                yield dict(mode=mode,case=case,harts=n,span=span,total=g['timed'],
                           aggregate=g['ipc'],cpi='%.9f'%(span/int(g['timed'])),
                           speedup='%.9f'%(n*solo/span),
                           fairness='%.9f'%(min(norm)/max(norm)),
                           skew=max(values)-min(values),
                           slowdown=' '.join('%.9f'%(1/x) for x in norm),
                           ipc=' '.join(t['ipc'] for t in rows),
                           clocks=' '.join(t['clocks'] for t in rows),
                           first=' '.join(t['first'] for t in rows),
                           last=' '.join(t['last'] for t in rows))


def panels(data):
    runs,threads,probes = data
    computed = list(derive(data))
    labels = {'gzu':'P','gzu-validation':'V'}
    output = ['% Derived by confluence/report.py from the checked numerical inputs.']
    def block(key,rows):
        output.append(r'\newcommand{\cf'+key+'}{%')
        output.extend(' & '.join(str(v) for v in row) + r'\\' for row in rows)
        output.append('}')
    def solo_twin(kind):
        return probes['static','gzu','1','0',kind]
    obs = [solo_twin(kind) for kind in ('early','check','store')]
    sample = []
    for title,field in [('First lookups','first'),('First hits','tagHit'),
                        ('First misses','tagMiss'),('All attempts','attempts'),
                        ('Accepted','accepted')]:
        sample.append([title]+[format(int(row[field]),',') for row in obs])
    sample.append(['Mean clocks to acceptance']+
                  [format(int(r['service'])/int(r['accepted']),'.3f') for r in obs])
    block('Example',sample)
    # The original and duet launchers are intentionally separate rows.
    direct = table(read('../crest/direct'),'core','key')
    cached = table(read('../terrace/bare'),'width','policy','case')
    paired_controls = []
    for width in ('4','8','shared'):
        for case in CASES:
            if width=='shared':
                a,b = (runs[mode,case,'1'] for mode in ('direct','cached'))
                ticks = 'makespan'
                image = 'image'
                label = 'Confluence'
            else:
                a,b = direct['crest'+width,case],cached[width,'cold',case]
                ticks = 'clocks'
                image = 'elf'
                label = 'Crest'+width
            check(a['image']==b[image] and a['timed']==b['timed'], 'solo control')
            t,s,u = int(a[ticks]),int(b[ticks]),int(a['timed'])
            paired_controls.append([label, labels[case], f'{t:,}', f'{s:,}',
                                    f'{u/t:.4f}',f'{u/s:.4f}',f'{100*(s/t-1):.2f}'])
    block('Controls',paired_controls)
    traffic = []
    activity = []
    for mode in ('static','cached'):
        for n in ('1','2'):
            k = mode,'gzu',n
            g = runs[k]
            def total(phase,field):
                return sum(int(probes[(*k,str(j),phase)][field]) for j in range(int(n)))
            misses = total('early','tagMiss')
            first = total('early','first')
            name = ('Twin' if mode=='static' else 'Shared')+' '+n
            fills = g['fills'] if mode=='static' else g['dAlloc']
            writes = g['backingWrites'] if mode=='static' else g['ramWrite']
            traffic.append([name,f'{first:,}',f'{misses:,}',f'{100*(first-misses)/first:.4f}',
                            format(total('check','accepted'),','),format(int(fills),','),format(int(writes),',')])
    block('Traffic',traffic)
    for h in ('0','1'):
        t = threads['cached','gzu','2',h]
        hist = list(map(int,t['noCommitHist'].split()))
        ticks = int(runs['cached','gzu','2']['cycles'])
        activity.append([h,format(int(t['mixedAbove4']),','),format(sum(hist),','),
                         format(hist[3],','),format(hist[4],','),format(hist[5],','),
                         f"{int(t['rows'])/ticks:.1f}"])
    block('Activity',activity)
    summary = []
    for z in computed:
        if z['harts']==1:
            continue
        mode,case = z['mode'],z['case']
        solo = runs[mode,case,'1']
        ipc = list(map(float,z['ipc'].split()))
        summary.append([labels[case], NAMES[mode], format(float(solo['ipc']),'.4f'),
                        format(ipc[0],'.4f'),format(ipc[1],'.4f'),format(z['span'],','),
                        format(float(z['aggregate']),'.4f'),format(float(z['speedup']),'.3f')])
    block('Summary',summary)
    return '\n'.join(output)+'\n'


def verify(write=False):
    check_probes(read('probes'))
    data = validate(read('groups'),read('threads'),read('demand'))
    text = panels(data)
    rows = list(derive(data))
    path = ROOT/'panels.tex'
    if write:
        from collect import save
        save(ROOT,'comparison',rows)
        path.write_text(text)
    check(path.read_text()==text, 'stale tables')
    check(read('comparison')==[{k:str(v) for k,v in r.items()} for r in rows],'stale comparisons')
    print('Confluence tested 12 GU100 runs, 18 hart intervals, 36 phase records and 10 directed cases')


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    verify(p.parse_args().write)
