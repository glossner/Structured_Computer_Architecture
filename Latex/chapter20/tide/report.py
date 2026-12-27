"""Check the selective re-read experiment without inferring a latency from probes."""
from pathlib import Path
import csv
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from confluence.report import check, table, CASES
from confluence.collect import save
from weave import report as weave
from reach import report as reach


def read(name):
    with (ROOT/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


def account(r):
    on,a,b,s,p,c,m,f,d,w=map(int,(r[k] for k in
        'enabled unknown eligible started probes clean changed faults abandoned waiting'.split()))
    check(on in (0,1) and a>=b>=s>=0 and min(c,m,f,d,p,w)>=0,'opportunities')
    check(on or s==p==w==0,'disabled')
    check(s==c+m+f+d and p>=c+m+f,'classification')
    check(s==0 or w>0,'missing waiting count')


def directed(rows):
    idx=table(rows,'test','memory','h','enabled')
    check(len(idx)==38,'directed coverage')
    for r in rows:
        account(r)
        check(int(r['cycles'])>0 and int(r['retired'])>0 and len(r['elf'])==64,'guest')
    for memory in ('direct','terrace'):
        for key in ('alias','byte','separate','false_link','late_store_alias','trained_fault','broken_value'):
            a,b=(idx[key,memory,'0',v] for v in ('0','1'))
            check(all(a[k]==b[k] for k in ('elf','retired','traps')),'input or result changed')
            if key in ('alias','byte','late_store_alias'):
                check(int(b['changed'])>0,'missing mismatch')
            if key=='separate':
                check(b['started']==b['clean']=='32','independent load checks')
        def guest(key,h='0'):
            return idx[key,memory,h,'1']
        r=guest('deny')
        check(r['traps']==r['faults']==r['started']=='1' and r['retired']=='45','late denial')
        r=guest('device')
        check(r['started']==r['probes']==r['traps']=='0','ordered device')
        for key in ('squash','peer'):
            r=guest(key)
            check(r['started']==r['abandoned']=='1' and r['probes']=='0','canceled')
        r=guest('peer','1')
        check(r['started']==r['clean']=='1' and r['abandoned']=='0','peer independence')
    return idx


def ordering(rows):
    check(table(rows,'service').keys()=={('ram',),('cache',)},'two memories')
    for r in rows:
        for keys in ('revoked retry fault','early store other read dependent'):
            ticks=[int(r[k]) for k in keys.split()]
            check(min(ticks)>0 and sorted(set(ticks))==ticks,'event order')
        check(r['pc']=='80000050','faulting PC')


def compare(rows):
    data=table(rows,'case')
    check(set(data)=={(c,) for c in CASES},'GU coverage')
    prior=table(weave.read('timed'),'case')
    branches=table(reach.read('timed'),'case','width')
    summary=[]
    for case in CASES:
        raw=data[case,]
        baseline=prior[case,]
        weave.matched(raw,baseline,branches[case,'10'])
        weave.counts(raw)
        stats={k[5:]:v for k,v in raw.items() if k.startswith('tide_')}
        check(stats['enabled']=='1' and stats['h']=='0' and int(stats['started'])>0,'on')
        account(stats)
        n=int(raw['clocks'])
        summary.append(dict(case=case,timed=raw['timed'],before=baseline['clocks'],
                            after=n,saved=int(baseline['clocks'])-n,ipc=raw['ipc'],**stats))
    return summary


def panels(idx):
    rows=[]
    def row(*cells):
        rows.append(' & '.join(str(x) if isinstance(x,str) else f'{x:,}' for x in cells)+r'\\')
    rows.extend([r'\begin{center}\small',r'\begin{tabular}{lrrrrrr}',r'\hline'])
    row('Test','Off','On','Started','Equal','Changed','Other')
    rows.append(r'\hline')
    for key,name in [('separate','Disjoint'),('alias','Same word'),('byte','One byte')]:
        a,b=(idx[key,'terrace','0',e] for e in ('0','1'))
        row(name,int(a['cycles']),*(int(b[k]) for k in ('cycles','started','clean','changed','abandoned')))
    rows.extend([r'\hline\end{tabular}',r'\end{center}'])
    return '\n'.join(rows)+'\n'



def guest_table(summary):
    rows=[r'\begin{center}\small',r'\begin{tabular}{lrrrrr}\hline',
          r'Set & Retired & Weave10 & Tide10 & Extra clocks & Tide IPC\\ \hline']
    for r in summary:
        name={'gzu':'P','gzu-validation':'V'}[r['case']]
        row=[name,*(f"{int(r[k]):,}" for k in ('timed','before','after')),
             f"{-r['saved']:,}",f"{float(r['ipc']):.4f}"]
        rows.append(' & '.join(row)+r'\\')
    return '\n'.join(rows+[r'\hline\end{tabular}',r'\end{center}'])+'\n'

def verify(write=False):
    idx=directed(read('probes'))
    ordering(read('events'))
    result=compare(read('timed'))
    tex=panels(idx)
    guests=guest_table(result)
    if write:
        save(ROOT,'comparison',result)
        (ROOT/'panels.tex').write_text(tex)
        (ROOT/'guests.tex').write_text(guests)
    check((ROOT/'guests.tex').read_text()==guests,'stale guest table')
    check(read('comparison')==[{k:str(v) for k,v in r.items()} for r in result],'comparison')
    check((ROOT/'panels.tex').read_text()==tex,'stale panel')
    print('Checked 38 Tide10 guest records, two event sequences and both GU100 jobs.')


if __name__=='__main__':
    verify('--write' in sys.argv)
