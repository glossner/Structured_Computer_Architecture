"""Reconcile eligible edges, actual pair issue, precise retirement and time."""
from pathlib import Path
import csv
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from confluence.report import check, rate, table, CASES
from confluence.collect import save
from reach import report as reach


def read(name):
    with (ROOT/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


def counts(r):
    allocated,issued,retired,timed=(int(r[k]) for k in
        ('pairAllocated','pairIssued','pairRetired','pairTimed'))
    check(0<=timed<=retired<=issued<=allocated,'pair order')
    check(r['enabled'] in ('0','1') and (r['enabled']=='1' or allocated==0),'disabled pair')
    a,b,u,g=map(int,(r['addresses'],r['data'],r['together'],r['stores']))
    check(0<=u<=min(a,b) and a+b-u==g,'store grants')
    return timed


def scans(r):
    v={k:int(x) for k,x in r.items() if k!='image'}
    n=v['eligible']
    check(0<v['sites']<=n<=v['adjacent']<=v['retired']//2,'eligibility')
    for a,b in [('plain','scaled'),('same','distinct'),('word','xlen'),('signed','unsigned')]:
        check(v[a]+v[b]==n and min(v[a],v[b])>=0,'pair categories')
    return n


def directed(rows):
    keys=('positive1','positive2','near','disabled','timer')
    idx=table(rows,'test','memory','h')
    check(len(rows)==12,'probe coverage')
    for key in keys:
        for h in (('0','1') if key=='positive2' else ('0',)):
            for mem in ('direct','cache'):
                r=idx[key,mem,h]
                check(counts(r)==0 and r['enabled']==str(int(key!='disabled')),'probe settings')
                check(len(r['elf'])==64 and int(r['cycles'])>0 and int(r['retired'])>0,'guest')
                if key=='timer':
                    pc='80000c48' if mem=='direct' else '800000bc'
                    check(r['traps']=='1' and r['cause']=='8000000000000007' and
                          r['pc']==pc and r['retired']=='1323','interrupt prefix')
                    check(int(r['pairRetired'])>0,'interrupted stream')
                    continue
                check(r['traps']=='0' and not (r['pc'] or r['cause']),'unexpected trap')
                check(r['elf']==idx[key,'direct',h]['elf'],'changed probe')
                if key.startswith('positive'):
                    expected=96 if (key,h)==('positive2','0') else 40
                    check(r['pairIssued']==r['pairRetired'] and
                          3*expected//4<=int(r['pairRetired'])<=expected,'coverage')
                else:
                    check(r['pairAllocated']=='0','false positive')
    return idx


def matched(r,control,branch):
    check(all(r[k]==control[k] for k in ('image','source','case')),'benchmark identity')
    check(all(r[k]==control[k] for k in ('body','begin','end','timed','retired','hart','width')),
          'retirement interval')
    check(r['mode']=='terrace' and r['traps']=='0,0' and r['width']=='10'
          and r['enabled']=='1' and r['hart']==r['h']=='0','configuration')
    check(all(r['branch_'+k]==branch[k] for k in ('branches','taken')),'conditional work')
    check(0<=int(r['branch_wrong'])<=int(r['branch_branches']),'direction errors')
    clk=int(r['clocks'])
    check(0<=int(r['first'])<=int(r['last'])<int(r['cycles']) and
          int(r['last'])-int(r['first'])+1==clk,'clock boundary')
    rate(r,clk)
    return reach.equipment(r)


def comparison(runs,streams):
    idx=table(runs,'case')
    scan=table(streams,'image')
    check(idx.keys()==scan.keys()=={(k,) for k in CASES},'coverage')
    ctrl=table(reach.read('groups'),'case','width')
    branch=table(reach.read('timed'),'case','width')
    result=[]
    for case in CASES:
        prev=ctrl[case,'10']
        r=idx[case,]
        stream=scan[case,]
        check(stream['retired']==r['timed'],'wrong scanner interval')
        ceiling=scans(stream)
        total=matched(r,prev,branch[case,'10'])
        used=counts(r)
        check(0<used<=ceiling and int(r['pairIssued'])<=total['issueTotal'],'pair opportunity')
        check(2*int(r['pairRetired'])<=total['commitTotal'],'retired pairs')
        result.append(dict(case=case,timed=r['timed'],control=prev['clocks'],clocks=r['clocks'],
                           saved=int(prev['clocks'])-int(r['clocks']),ipc=r['ipc'],eligible=ceiling,
                           used=used,capture=f'{100*used/ceiling:.3f}',whole=total['commitTotal'],
                           grants=total['issueTotal'],ctrlGrants=reach.equipment(prev)['issueTotal'],
                           issuedPairs=r['pairIssued'],retiredPairs=r['pairRetired'],
                           wrong=r['branch_wrong'],built=total['allocated']))
    return result


def panels(records):
    rows=[]
    def row(*cells):
        rows.append(' & '.join(str(x) if isinstance(x,str) else f'{x:,}' for x in cells)+r'\\')
    rows.extend([r'\begin{center}\small',r'\begin{tabular}{lrrrrr}',r'\hline'])
    row('Set','Reach10 clocks','Weave10 clocks','Saved','IPC','Pairs used')
    rows.append(r'\hline')
    for name,r in zip(('P','V'),records):
        row(name,int(r['control']),int(r['clocks']),r['saved'],f"{float(r['ipc']):.4f}",r['used'])
    rows.extend([r'\hline\end{tabular}',r'\end{center}'])
    return '\n'.join(rows)+'\n'


def verify(write=False):
    directed(read('probes'))
    results=comparison(read('timed'),read('pairs'))
    panel=panels(results)
    if write:
        save(ROOT,'comparison',results)
        (ROOT/'panels.tex').write_text(panel)
    check(read('comparison')==[{k:str(x) for k,x in r.items()} for r in results],'comparison')
    check((ROOT/'panels.tex').read_text()==panel,'stale panel')
    print('Weave10 verified two complete GU intervals and twelve hart probes.')


if __name__=='__main__':
    verify('--write' in sys.argv)
