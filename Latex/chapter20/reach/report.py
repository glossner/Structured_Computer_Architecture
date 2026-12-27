"""Check queue credits, operation-class ceilings and timed work in Reach8/10."""
from pathlib import Path
import csv
from decimal import Decimal as D
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from confluence.report import check, rate, phases, table, CASES
from confluence.collect import save
from grove import report as grove


def read(name):
    with (ROOT/(name+'.csv')).open() as src:
        return list(csv.DictReader(src))


def equipment(row):
    w=int(row['width'])
    c=int(row['cycles'])
    check(w in (8,10) and c>0,'width or cycles')
    result={}
    for k,limit in [('admitted',16),('buffered',48),('decoded',w),('allocated',w),
                    ('predictedTaken',2),('issueTotal',w),('commitTotal',w)]:
        counts=list(map(int,row[k].split()))
        check(len(counts)==limit+1 and sum(counts)==c and min(counts)>=0,'bad histogram '+k)
        result[k]=sum(i*n for i,n in enumerate(counts))
        result[k+'Full']=counts[-1]
    for k,field in [('issueTotal','issued'),('commitTotal','retired')]:
        check(sum(int(n) for n in row[field].split(','))==result[k],field)
    check(result['issueTotalFull']==int(row['maxGrants']),'full grants')
    check(result['allocated']<=result['decoded'] and result['allocated']<=result['admitted'],
          'overdraft')
    check(result['predictedTaken']<=result['admitted'],'turns')
    size=int(row['bytes'])
    check(0<=size<=128*c and size%64==0,'fetch bandwidth')
    result['doubleMin']=max(0,size//64-c)
    return result


def directed(rows):
    data=table(rows,'test','mode','width')
    check(len(data)==24,'probe coverage')
    for key in ('band1','band2','turns1','turns2','drain1','mixed2'):
        base=data[key,'direct','8']
        for m in ('direct','terrace'):
            for w in ('8','10'):
                r=data[key,m,w]
                counts=equipment(r)
                check(all(len(r[k])==64 and r[k]==base[k] for k in ('elf','reference')),
                      'probe binary or Spike')
                check((int(r['sharedDecode'])>0)==(int(r['mixed'])>0)==key.endswith('2'),
                      'shared grant')
                check(r['traps']==('1,0' if key=='mixed2' else '0,0'),'hart fault')
                if key=='turns1':
                    check(counts['predictedTakenFull']==(245 if m=='direct' else 70),'two turns')
                if key=='band1':
                    check(r['retired']=='3257,0','bandwidth probe')
                    facts=(int(r['cycles']),counts['issueTotalFull'],counts['commitTotalFull'],
                           counts['admittedFull'])
                    check(facts=={('8','direct'):(444,399,403,6),('10','direct'):(363,312,321,7),
                                  ('8','terrace'):(10584,399,249,204),('10','terrace'):(10585,0,166,204)}[w,m],
                          'bandwidth measurement')
    check(equipment(data['band1','direct','10'])['doubleMin']==313,'minimum paired reads')
    return data


def cold(rows):
    cases=table(rows,'program','width','grove','mask')
    prior=table(grove.read('cold'),'program','grove','mask')
    check(len(cases)==10,'cold sample count')
    for prog,versions in [('coremark',['00','10','20']),('fir',['00','23'])]:
        for w in ('8','10'):
            for p,m in versions:
                r=cases[prog,w,p,m]
                n=equipment(r)['commitTotal']
                ref=prior[prog,p,m]
                check(r['policy']==m and r['elf']==ref['elf'] and r['mode']=='terrace' and
                      int(ref['retired'])==n and r['traps']=='0,0','cold workload')
                grove.account(dict(r,hart='0',traps='0'),n,True)
    return cases


def timed(groups,outcomes,demand):
    by=table(groups,'case','width')
    scores=table(outcomes,'case','width')
    ls=table(demand,'case','width','kind')
    check(by.keys()==scores.keys()=={(c,w) for c in CASES for w in ('8','10')} and len(ls)==12,
          'two widths and two jobs')
    old=table(grove.read('groups'),'case','grove','mask')
    hart=table(grove.read('threads'),'case','grove','mask')
    branch=table(grove.read('timed'),'case','grove','mask')
    result=[]
    for case in CASES:
        parent=(case,'1','0')
        previous=old[parent]
        prior=int(previous['makespan'])
        for w in ('8','10'):
            r=by[case,w]
            o=scores[case,w]
            totals=equipment(r)
            check(all(r[k]==previous[k] for k in ('image','source','retired','timed')),
                  'benchmark identity')
            check(all(r[k]==hart[parent][k] for k in ('body','begin','end','hart')),
                  'retirement interval')
            clk=int(r['clocks'])
            check(0<=int(r['first'])<=int(r['last'])<int(r['cycles']) and
                  int(r['last'])-int(r['first'])+1==clk,'edge span')
            rate(r,clk)
            check(r['mode']=='terrace' and r['mixed']==r['sharedDecode']=='0'
                  and r['traps']=='0,0','service')
            check(o['grove']=='1' and all(o[k]==branch[parent][k] for k in ('branches','taken')),
                  'timed directions')
            grove.account(o,int(r['timed']),False)
            phases([ls[case,w,k] for k in ('early','check','store')],r)
            result.append(dict(case=case,width=w,timed=r['timed'],clocks=clk,ipc=r['ipc'],
                               predecessor='Grove8' if w=='8' else 'Reach8',saved=prior-clk,
                               change=f'{100*D(prior-clk)/prior:+.3f}',errors=o['wrong'],
                               offered=totals['decoded'],allocated=totals['allocated'],
                               issued=totals['issueTotal'],whole=totals['commitTotal'],
                               two=totals['predictedTakenFull'],full=totals['issueTotalFull'],
                               no_supply=r['window_empty'],cycles=r['cycles']))
            prior=clk
    return result


def row(*cells):
    return ' & '.join(f'{v:,}' if isinstance(v,int) else str(v) for v in cells)+r'\\'


def box(fmt,header,lines):
    return '\n'.join([r'\begin{center}\small',r'\setlength{\tabcolsep}{4pt}',
               r'\begin{tabular}{@{}'+fmt+r'@{}}',r'\toprule',row(*header),
               r'\midrule',*lines,r'\bottomrule',r'\end{tabular}',r'\end{center}',''])


def probe_table(data):
    lines=[]
    for m in ('direct','terrace'):
        for w in ('8','10'):
            r=data['band1',m,w]
            stats=equipment(r)
            lines.append(row('RAM' if m=='direct' else 'Cached',w,int(r['cycles']),
                             stats['issueTotalFull'],stats['commitTotalFull']))
    return box('lrrrr',['Service','Width','Clocks','Full issue','Full retirement'],lines)


def measurements(data):
    lines=[]
    for t in data:
        lines.append(row('P' if t['case']=='gzu' else 'V','Reach'+t['width'],
                         t['predecessor'],t['clocks'],f"{D(t['ipc']):.4f}",t['saved'],
                         t['change']+r'\%'))
    return box('lllrrrr',['Job','Machine','Control','Clocks','IPC','Saved','Saving'],lines)


def verify(write=False):
    probes=directed(read('directed'))
    pilots=cold(read('cold'))
    results=timed(*(read(k) for k in ('groups','timed','demand')))
    check([(r['clocks'],r['errors'],r['saved']) for r in results]==[
           (7005788,'159960',-7760),(6811430,'177724',194358),
           (6935179,'136149',-2255),(6687244,'132494',247935)],'timed comparison')
    p=table(read('groups'),'case','width')['gzu','10']
    q=equipment(p)
    check([int(p[k]) for k in ('cycles','window_full','window_peak')]==[6821104,3297990,128],
          'window pressure')
    check([q[k] for k in ('decoded','allocated','issueTotal','commitTotal','admittedFull',
           'predictedTakenFull','decodedFull','allocatedFull','issueTotalFull','buffered')]==[
           66922685,41065938,39990816,34373590,618546,1000556,6553048,2760335,834132,221493347],
          'presentation example')
    check([int(pilots['coremark',w,'1','0']['cycles']) for w in ('8','10')]==[93916,88320],
          'cold invocation')
    check([int(pilots['fir',w,p,m]['cycles']) for p,m in [('0','0'),('2','3')]
           for w in ('8','10')]==[17395,16817,17106,16484],'cold FIR')
    for name,text in [('probes',probe_table(probes)),('panels',measurements(results))]:
        path=ROOT/(name+'.tex')
        if write:
            path.write_text(text)
        check(path.read_text()==text,'stale '+name+' table')
    if write:
        save(ROOT,'comparison',results)
    check(read('comparison')==[{k:str(v) for k,v in r.items()} for r in results],'stale comparison')
    print('Verified Reach8 and Reach10 across 24 directed, ten cold and four GU100 jobs.')


if __name__=='__main__':
    verify('--write' in sys.argv)
