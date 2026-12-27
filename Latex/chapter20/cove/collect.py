"""Extract clock intervals after the Cove tests have verified each architectural stream."""
from collections import Counter
from pathlib import Path
import csv
import hashlib
import re
import subprocess
import sys


def need(ok,why):
    if not ok:
        raise ValueError(why)


def digest(lines):
    return hashlib.sha256(('\n'.join(lines)+'\n').encode()).hexdigest()


def result(d,name,mode,width):
    elt=d/(name+'.elf')
    log=(d/f'{name}-{mode}.log').read_text()
    status,=re.findall(r'^shared mode=.*$',log,re.M)
    need(f'mode={mode} check=0' in status and 'exit=1 visible=1' in status,status)
    recs=(d/f'{name}-{mode}.trace').read_text().splitlines()
    edges=(d/f'{name}-{mode}.vectors').read_text().splitlines()
    values=[row.split(' ',2)[2] for row in edges if row.startswith('R ')]
    events=[row.split(' ',1)[1] for row in recs]
    traps=[int(c) for c in re.findall(r'^trap h0 .*?cause=(\d+)',log,re.M)]
    need(traps==([2]*3 if name=='cove-state' else []),traps)
    need(f'retired={len(recs)},0' in status and f'traps={len(traps)},0' in status,status)
    row=dict(name=name,memory=mode,positions=width,
             clocks=int(re.search(r'\bcycles=(\d+)',status)[1]),retired=len(recs),
             results=len(values),traps=len(traps),image=hashlib.sha256(elt.read_bytes()).hexdigest(),
             stream=digest(events),values=digest(values))
    for key in ('independent','dependent','peak','mixed','edge_count','at_limit'):
        row[key]=0
    if name=='cove-state':
        return row
    symbols=subprocess.check_output(['riscv64-unknown-elf-nm',elt],text=True)
    rows=[record.split() for record in recs]
    for label,n in [('independent',192),('dependent',64)]:
        base=int(re.search(r'^(\w+) [tT] '+label+'$',symbols,re.M)[1],16)
        group=[(int(r[0]),int(r[3],16),int(r[4],16)) for r in rows if base<=int(r[3],16)<base+4*n]
        need(len(group)==n and all(a[0]<=b[0] for a,b in zip(group,group[1:])),label)
        for j,(tick,pc,op) in enumerate(group):
            rd=12 if n==64 else 16+j%12
            need(pc==base+4*j and op==(0xa2112077 | rd<<7),label)
        row[label]=group[-1][0]-group[0][0]+1
    need(all(int(r[4],16)&127!=87 or (int(r[4],16)>>12)&7==7 for r in rows),'unexpected vector operation')
    grants=[tuple(map(int,r.split()[1:])) for r in edges if r.startswith('G ')]
    need(all(v>=0 and f>=0 and 0<v+f<=6 for t,v,f in grants),'shared limit')
    hist=Counter(v for t,v,f in grants)
    row.update(peak=max(hist),mixed=sum(v>0 and f>0 for t,v,f in grants),
               edge_count=len(grants),at_limit=hist[width])
    need(row['peak']==width and row['mixed']>0,row)
    return row


def collect(target,paths):
    rows=[result(Path(path),guest,mode,w) for w,path in paths
          for guest in ('cove','cove-state') for mode in ('direct','terrace')]
    for guest in ('cove','cove-state'):
        same={(r['image'],r['stream'],r['values']) for r in rows if r['name']==guest}
        need(len(same)==1,'changed architectural work')
    with Path(target).open('w') as file:
        w=csv.DictWriter(file,rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


if __name__=='__main__':
    need(len(sys.argv)==4,'collect.py table.csv two_outputs six_outputs')
    collect(sys.argv[1],[(2,sys.argv[2]),(6,sys.argv[3])])
