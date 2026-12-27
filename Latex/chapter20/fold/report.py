"""Recompute the ready-copy and integer-constant controls."""
from decimal import Decimal as D
from pathlib import Path
import csv
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from relay import report as relay
from confluence.report import check, table, buckets, phases, rate, CASES

COUNTS = 'possible fresh unready moves literals keptMoves keptLiterals'.split()


def read(name):
    with (ROOT/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


def account(row, retired):
    relay.validate_guess(row)
    mask = int(row['mask'])
    possible,fresh,busy,moves,literals,m,l = [int(row[k]) for k in COUNTS]
    check(mask in range(4) and min(int(row[k]) for k in COUNTS)>=0,'illegal counters')
    check(possible==fresh+busy+moves,'unclassified source')
    check(m<=moves and l<=literals and m+l<=retired,'retired shortcuts')
    check((mask&1 or not possible) and (mask&2 or not literals),'disabled shortcut')


def directed(rows):
    tests = dict(copies=38,word_sign=38,squash_wrap=1619,fresh=915,killed_copy=164)
    data = table(rows,'test','mode','wait','mask')
    check(len(data)==80,'case count')
    for name,n in tests.items():
        base = data[name,'direct','0','0']
        for memory in ['direct','terrace']:
            for wait in ['0','5']:
                for m in range(4):
                    r = data[name,memory,wait,str(m)]
                    check(r['policy']=='3' and r['hart']=='0' and int(r['retired'])==n
                          and r['traps']=='0' and int(r['cycles'])>0,'case identity')
                    check(all(len(r[k])==64 and r[k]==base[k] for k in ['elf','stream']),'stream mismatch')
                    account(r,n)
                    if m&1 and name=='killed_copy':
                        check(int(r['moves'])>0 and int(r['keptMoves'])==0,'wrong path survived')
                    if m&1 and name=='fresh':
                        check(int(r['keptMoves'])>=128 and int(r['fresh'])+int(r['unready'])>0,'fallback')
    return data


def fir(rows):
    controls = relay.programs(relay.read('classics'))
    prior = controls['fir','0']
    data = table(rows,'policy','mask')
    check(set(data)=={('0',str(m)) for m in range(4)}|{('3','3')},'FIR settings')
    for r in rows:
        check(all(r[k]==prior[k] for k in ('mode','elf','retired','traps')),'FIR identity')
        check(r['test']=='fir' and r['wait']=='0','FIR memory')
        account(r,int(r['retired']))
    check(data['0','0']['cycles']==prior['cycles'],'FIR baseline')
    return data


def timed(groups,harts,demand):
    previous,_,old = relay.validate(*(relay.read(k) for k in ('groups','threads','demand')))
    keys = ('policy','mask','case')
    runs,stats = table(groups,*keys),table(harts,*keys)
    lookups = table(demand,*keys,'h','kind')
    wanted = {('0','0','gzu')} | {(p,m,c) for p,m in ['01','02','03','23'] for c in CASES}
    check(set(runs)==wanted,'trial coverage')
    check(runs.keys()==stats.keys() and len(lookups)==3*len(runs),'counters')
    result = []
    for key,g in sorted(runs.items()):
        policy,mask,case = key
        r = stats[key]
        base = old[0]['cached',case,'1']
        who = old[1]['cached',case,'1','0']
        check(all(g[k]==base[k] for k in ('mode','source','image','timed','harts')), 'GU image')
        check(all(r[k]==who[k] for k in ('hart','harts','mode','body','begin','end','timed')), 'GU region')
        c = int(g['cycles'])
        first,last = int(r['first']),int(r['last'])
        check(0<=first<=last<c and last-first+1==int(r['clocks'])==int(g['makespan']),'ROI')
        rate(r,last-first+1)
        rate(g,last-first+1)
        check(g['mixed']==r['mixedAbove4']=='0','unexpected peer')
        for k,hist,total in [('retired','retireHist','commitTotal'),('issue','issueHist','issueTotal')]:
            count,other = map(int,g[k].split(','))
            check(not other and buckets(g[total],c,count)==buckets(r[hist],c,count),'whole histograms')
        check(buckets(g['issueTotal'],c)[8]==int(g['all8']),'all issue slots')
        phases([lookups[key+('0',k)] for k in ('early','check','store')],g)
        account(r,int(g['retired'].split(',')[0]))
        reference = int((previous[policy,case,'1'] if int(policy) else base)['makespan'])
        if mask=='0':
            check(all(g[k]==v for k,v in base.items()), 'off group')
            check(all(r[k]==v for k,v in who.items()), 'off counters')
        delta = reference-int(g['makespan'])
        result.append(dict(policy=policy,mask=mask,case=case,prior=reference,
                           span=g['makespan'],retired=g['timed'],ipc=g['ipc'],saved=delta,
                           saved_percent=f'{100*D(delta)/reference:+.5f}',
                           keptMoves=r['keptMoves'],keptLiterals=r['keptLiterals']))
    return result


def render(summary):
    controls = relay.original.read('groups')
    name = relay.read('groups')
    def prior(rows,k,c):
        r, = [r for r in rows if r['harts']=='1' and r['mode']=='cached' and r['case']==c
              and r.get('policy','0')==k]
        return r['makespan'],r['ipc']
    data = table(summary,'policy','mask','case')
    def cell(k,m,c):
        if m=='0':
            clocks,ipc = prior(controls if k=='0' else name,k,c)
        else:
            r = data[k,m,c]
            clocks,ipc = r['span'],r['ipc']
        return f'{int(clocks):,} & {D(ipc):.5f}'
    lines = [r'% Generated by fold/report.py',
             r'\begin{center}\small',
             r'\begin{tabular}{@{}lrrrr@{}}',
             r'\toprule',
             r'& \multicolumn{2}{c}{Performance} & \multicolumn{2}{c}{Validation}\\',
             r'\cmidrule(lr){2-3}\cmidrule(lr){4-5}',
             r'Shortcuts & Clocks & IPC & Clocks & IPC\\',
             r'\midrule']
    for code,label in [('00','Off'),('01','Copies'),('02','Literals'),('03','Both'),
                       ('20','Store name'),('23','Store name and both')]:
        if code=='20':
            lines.append(r'\midrule')
        lines.append(label+' & '+' & '.join(cell(*code,c) for c in CASES)+r'\\')
    return '\n'.join(lines+[r'\bottomrule',r'\end{tabular}',r'\end{center}',''])


def changed_states(rows):
    keys = ('test','implementation','wait_bound')
    prior = table(relay.original.read('litmus'),*keys)
    data = table(rows,*keys)
    check(data.keys()==prior.keys(), 'litmus cases')
    different = [k for k,r in data.items() if r['observed']!=prior[k]['observed']]
    check(len(different)==8 and all(k[1]=='VConfluence' for k in different),'schedule differences')
    case = ('SB','VConfluence','0')
    check(prior[case]['observed']=='0:x7=1 1:x7=1' and
          data[case]['observed']=='0:x7=0 1:x7=1','SB example')


def verify(write=False):
    changed_states(read('litmus'))
    direct = directed(read('directed'))
    firing = fir(read('fir'))
    fresh = [direct['fresh','direct','0',str(k)] for k in range(4)]
    check([(int(r['issue']),int(r['cycles'])) for r in fresh]==
          [(939,1664),(811,1664),(838,1643),(710,1643)],'grant example')
    wasted = direct['killed_copy','direct','0','1']
    check([int(wasted[k]) for k in ('moves','fresh','keptMoves')]==[24,24,0],'discarded copies')
    check({r['cycles'] for r in firing.values()}=={'17662'},'FIR clocks')
    check([int(firing['0','3'][k]) for k in COUNTS]==[1031,2,1027,2,186,2,101],'FIR copies')
    rows = read('threads')
    data = timed(read('groups'),rows,read('demand'))
    shortcuts = table(rows,'policy','mask','case')['0','3','gzu']
    check([int(shortcuts[k]) for k in COUNTS]==
          [3213063,1187849,1451019,574195,2102194,493697,1659457], 'launch counts')
    by = table(data,'policy','mask','case')
    a,b,c = (by['0',str(k),'gzu'] for k in range(1,4))
    check((a['saved'],b['saved'],a['saved']+b['saved']-c['saved'])==(10855,108294,713),
          'interaction example')
    before = sum(by['0','3',k]['prior'] for k in CASES)
    mid = sum(int(by['0','3',k]['span']) for k in CASES)
    end = sum(int(by['2','3',k]['span']) for k in CASES)
    check((before,mid,end)==(15182885,14938230,14937378),'two-input clock counts')
    check([int(by['0','3',k]['span'])-int(by['2','3',k]['span']) for k in CASES]==[645,207],
          'incremental store name')
    check(round(D(before)/end,5)==D('1.01644') and round(100*D(before-end)/before,3)==D('1.617'),
          'period budget')
    text = render(data)
    if write:
        from confluence.collect import save
        save(ROOT,'comparison',data)
        (ROOT/'panels.tex').write_text(text)
    check((ROOT/'panels.tex').read_text()==text,'stale Fold8 tables')
    check(read('comparison')==[{k:str(v) for k,v in row.items()} for row in data],'stale comparison')
    return data


if __name__=='__main__':
    from argparse import ArgumentParser
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    summary = verify(parser.parse_args().write)
    print('Verified 80 directed checks, 5 FIR runs and',len(summary),'GU100 runs')
