"""Reconcile timed retirement masks, correct-path replay and whole-job events."""
import csv
from decimal import Decimal as D
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from confluence import report as control
from confluence.report import check, table, buckets, rate, phases, CASES
from confluence.collect import save
from fold import report as fold

HIST = ('2/6/18/54','4/12/36/108')
DIRECTIONS = 'branches taken wrong localWrong tageWrong scWrong fixed harmed provider alternate'.split()
PREDICTORS = ('Local','TAGE','TAGE-SC')


def read(name):
    with (ROOT/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


def account(r, retired, whole):
    counters = [int(r[k]) for k in DIRECTIONS]
    n,taken,wrong,local,tage,sc,fix,harm,seen,alt = counters
    choice = int(r['grove'])
    check(min(counters)>=0 and max(counters)<=n<=retired,'branch counts')
    check(choice in range(3) and wrong==(local,tage,sc)[choice],'selector')
    check(alt<=seen and fix<=tage and harm<=sc and fix+harm<=n and
          tage+harm==sc+fix,'shadow counts')
    if whole:
        check(0<int(r['trained'])<=min(n,int(r['cycles'])),'update edges')
        check(int(r['redirects'])==int(r['repaired']),'redirect edges')
        check(r['hart']=='0' and r['traps']=='0','application hart')
        fold.account(r,retired)
    else:
        check(not {'trained','repaired'} & r.keys(),'edge count inside slot interval')


def directed(rows):
    index=table(rows,'mode','policy','grove','wait')
    check(len(index)==24,'recovery coverage')
    for mem in ('direct','terrace'):
        for m in '03':
            for g in '012':
                for wait in ('0','5'):
                    r=index[mem,m,g,wait]
                    check(r['mask']==m and (r['retired'],r['branches'],r['taken'])==
                          ('2376','488','159'),'taken to fall-through')
                    check(all(len(r[k])==64 and r[k]==rows[0][k] for k in ('stream','elf')),
                          'architectural mismatch')
                    account(r,2376,True)
    return index


def replay(rows):
    base=table(control.read('groups'),'mode','case','harts')
    result=table(rows,'case','entries','histories')
    check(len(result)==16,'replay sweep')
    for case in CASES:
        ref=result[case,'1024',HIST[1]]
        for size in (128,256,512,1024):
            for lengths in HIST:
                r=result[case,str(size),lengths]
                check(r['retired']==base['cached',case,'1']['timed'] and
                      all(r[k]==ref[k] for k in ('conditional','taken','direct','indirect','localErrors')),
                      'replay envelope')
                check(sum(int(r[k]) for k in ('shortest','short','medium','long'))==int(r['providers']),
                      'provider breakdown')
                counts=[int(r[k]) for k in r if k not in ('histories','case','retired','entries')]
                check(0<=min(counts) and max(counts)<=int(r['conditional'])<=int(r['retired']),
                      'replay range')
                check(int(r['alternate'])<=int(r['providers']),'alternate')
                check(int(r['tageErrors'])+int(r['harms'])==int(r['scErrors'])+int(r['fixes']),
                      'immediate correction')
        for size,benefit in [('512',False),('1024',True)]:
            r=result[case,size,HIST[1]]
            check((int(r['scErrors'])<int(r['tageErrors']))==benefit,'SC capacity example')
    return result


def pilots(rows):
    base=table(fold.relay.read('classics'),'program','policy')
    by=table(rows,'program','policy','grove')
    check(set(by)=={(p,'0',g) for p in ('coremark','fir') for g in '012'} |
          {('fir','3','2')},'cold coverage')
    for (p,r,g),v in by.items():
        ref=base[p,'0']
        check(v['mask']==r and all(v[k]==ref[k] for k in ('mode','elf','retired','traps')),
              'short program identity')
        check(v['branches']==by[p,'0','0']['branches'] and v['taken']==by[p,'0','0']['taken'],
              'short branch stream')
        if g=='0':
            check(v['cycles']==ref['cycles'],'cold control')
        account(v,int(v['retired']),True)
    return by


def measure(groups,threads,demand,slots,model):
    base=table(control.read('groups'),'mode','case','harts')
    before=table(control.read('threads'),'mode','case','harts','hart')
    folded=table(fold.read('groups'),'policy','mask','case')
    keys=('case','grove','policy','mask')
    jobs=table(groups,*keys)
    harts=table(threads,*keys)
    scored=table(slots,*keys)
    tickets=table(demand,*keys,'h','kind')
    bare={(c,g,'0','0') for c in CASES for g in '012'}
    check(bare<=jobs.keys(),'missing direction control')
    cost=lambda g:sum(int(jobs[c,g,'0','0']['makespan']) for c in CASES)
    best=min('12',key=cost)
    check(jobs.keys()==bare|{(c,best,'2','3') for c in CASES},'cumulative selection')
    check(jobs.keys()==harts.keys()==scored.keys() and len(tickets)==24,'report coverage')
    summary=[]
    for key,g in sorted(jobs.items(),key=lambda pair:(pair[0][0],pair[0][3],pair[0][1])):
        case,mode,r,m=key
        h,o=harts[key],scored[key]
        root=base['cached',case,'1']
        old=before['cached',case,'1','0']
        tape=model[case,'1024',HIST[1]]
        check(all(g[k]==root[k] for k in ('mode','source','image','timed','harts','retired')),
              'GU ELF or instruction count')
        check(all(h[k]==old[k] for k in ('mode','hart','body','begin','end','timed','harts')),
              'timer or hart changed')
        if mode=='0':
            check(all(g[k]==v for k,v in root.items()) and all(h[k]==v for k,v in old.items()),
                  'local baseline')
        clocks=int(g['cycles'])
        start,stop=int(h['first']),int(h['last'])
        span=stop-start+1
        check(0<=start<=stop<clocks and span==int(g['makespan'])==int(h['clocks']),'timer clocks')
        for item in (h,g):
            rate(item,span)
        check(g['mixed']==h['mixedAbove4']=='0','unexpected peer')
        for k,hist,total in [('retired','retireHist','commitTotal'),('issue','issueHist','issueTotal')]:
            n,other=map(int,g[k].split(','))
            check(not other and buckets(g[total],clocks,n)==buckets(h[hist],clocks,n),'whole counts')
        check(buckets(g['issueTotal'],clocks)[8]==int(g['all8']),'full grants')
        phases([tickets[key+('0',kind)] for kind in ('early','check','store')],g)
        account(dict(h,cycles=clocks),int(g['retired'].split(',')[0]),True)
        account(o,int(g['timed']),False)
        check(all(0<=int(o[k])<=int(h[k]) for k in DIRECTIONS),'slice outside job')
        check(tape['conditional']==o['branches'] and tape['taken']==o['taken'],
              'different conditional stream')
        prior=int((root if m=='0' else folded[r,m,case])['makespan'])
        summary.append(dict(case=case,predictor=PREDICTORS[int(mode)],policy=r,mask=m,
                            retired=g['timed'],clocks=span,ipc=g['ipc'],prior=prior,saved=prior-span,
                            conditional=o['branches'],wrong=o['wrong'],
                            mpki=f"{1000*D(o['wrong'])/D(g['timed']):.5f}",
                            fixes=o['fixed'],harms=o['harmed'],shadow=o['tageWrong'],
                            trainedWhole=h['trained'],redirectWhole=h['redirects']))
    return summary


def panel(head,body,columns):
    lines=[r'\begin{center}\small', r'\setlength{\tabcolsep}{4pt}',
           r'\begin{tabular}{@{}'+columns+r'@{}}', r'\toprule',head+r'\\',r'\midrule']
    for cells in body:
        lines.append(' & '.join(cells)+r'\\')
    return '\n'.join(lines+[r'\bottomrule',r'\end{tabular}',r'\end{center}'])+'\n'


def fmt(n):
    return f'{int(n):,}'


def replay_tex(data):
    rows=[]
    for size in ('128','256','512','1024'):
        for lengths in HIST:
            cells=[fmt(size),lengths]
            for case in CASES:
                r=data[case,size,lengths]
                cells.extend(fmt(r[k]) for k in ('tageErrors','scErrors'))
            rows.append(cells)
    return (r'\noindent\textbf{Direction errors in immediate-update replay.} '
            r'P uses the performance seeds and V the validation seeds.'+'\n'+
            panel('Entries & Lengths & P TAGE & P SC & V TAGE & V SC',rows,'rlrrrr'))


def results(data):
    rows=[]
    for r in data:
        name=r['predictor']+(' plus' if r['mask']=='3' else '')
        rows.append(['P' if r['case']=='gzu' else 'V',name,
                     fmt(r['wrong']),r['mpki'],
                     fmt(r['clocks']),f"{D(r['ipc']):.4f}",fmt(r['saved'])])
    return panel('Job & Direction & Errors & MPKI & Clocks & IPC & Saved',rows,'llrrrrr')


def check_claims(rows,threads):
    index=table(rows,'case','predictor','mask')
    plain=[index[c,'TAGE','0'] for c in CASES]
    corrected=[index[c,'TAGE-SC','0'] for c in CASES]
    local=[index[c,'Local','0'] for c in CASES]
    check(sum(int(x['clocks']) for x in local)==15182885,'baseline pair')
    check(sum(int(x['clocks']) for x in plain)==13930952,'tagged pair')
    check([int(x['clocks']) for x in plain+corrected]==
          [6998028,6932924,7097641,6949570],'tagged executions')
    check([int(x['wrong']) for x in plain+corrected]==
          [156960,133955,189582,138557],'direction errors')
    check([int(corrected[0][k]) for k in ('fixes','harms','shadow')]==[5268,26998,167852],
          'corrector example')
    first=table(threads,'case','grove','mask')['gzu','1','0']
    check(int(first['trained'])==3097234 and int(first['branches'])==5236215,'updates')
    check(int(plain[0]['conditional'])==5233995,'timed branch count')
    check(all((c,'TAGE','3') in index for c in CASES),'winner')
    cumulative=[index[c,'TAGE','3'] for c in CASES]
    check([int(x['clocks']) for x in cumulative]==[6917041,6956074] and
          [int(x['saved']) for x in cumulative]==[537704,526559],'compounded savings')
    check([int(a['clocks'])-int(b['clocks']) for a,b in zip(plain,cumulative)]==
          [80987,-23150],'interaction')


def verify(write=False):
    m=replay(read('model'))
    directed(read('directed'))
    p=pilots(read('cold'))
    probe=p['coremark','0','2']
    check([int(probe[k]) for k in ('branches','trained','tageWrong','fixed','harmed','wrong')]==
          [70296,45175,3395,169,269,3495],'short shadow example')
    check([int(p['coremark','0',g]['cycles']) for g in '012']==[98850,94735,95412],'cold program')
    check(p['coremark','0','1']['wrong']=='3242','standalone TAGE')
    check([int(p['fir','0',g]['cycles']) for g in '012']==[17662,17373,17373],'cold FIR')
    data=measure(*(read(k) for k in ('groups','threads','demand','timed')),m)
    check_claims(data,read("threads"))
    for name,text in [('replay',replay_tex(m)),('panels',results(data))]:
        f=ROOT/(name+'.tex')
        if write:
            f.write_text(text)
        check(f.read_text()==text,'stale Grove8 table')
    if write:
        save(ROOT,'comparison',data)
    check(read('comparison')==[{k:str(v) for k,v in r.items()} for r in data],'stale direction totals')
    print('Grove8 verified 24 recovery trials, 16 replay rows, 7 cold runs and 8 timed jobs.')


if __name__=='__main__':
    verify('--write' in sys.argv)
