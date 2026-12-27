"""Rebuild Delta evidence from the checked raw kernel events, not the printed table."""
from pathlib import Path
import io, sys, re, csv, contextlib, hashlib
from collections import Counter
from argparse import ArgumentParser
p=ArgumentParser(description=__doc__)
p.add_argument('summit_scripts',type=Path)
p.add_argument('runs',type=Path)
p.add_argument('out',type=Path)
args=p.parse_args()
sys.path.insert(0,str(args.summit_scripts.resolve()))
from delta import rates
from inlet import check
work=args.runs
out=args.out
out.mkdir(exist_ok=True,parents=True)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def dump(name,data):
    target=out/(name+'.csv')
    st=io.StringIO()
    w=csv.DictWriter(st,list(data[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(data)
    if target.exists():
        check(target.read_text()==st.getvalue(),target)
    else:
        target.write_text(st.getvalue())
    print(name,len(data),sha(target.read_bytes()))
cases=[];gaps=[];stats=[];shapes={}
for late in [0,1]:
    path=work/f'half-{late}'
    for name in ['delta','delta-round','delta-restart','delta-rates']:
        for mode in ['direct','terrace']:
            f=path/f'{name}-{mode}'
            log=f.with_suffix('.log').read_text()
            line,=re.findall(r'^shared mode=.*$',log,re.M)
            fields=dict(re.findall(r'(\w+)=([\w,]+)',line))
            check(fields['exit']==fields['visible']=='1' and fields['mode']==mode,line)
            words=f.with_suffix('.trace').read_text().splitlines()
            vecs=f.with_suffix('.vectors').read_text().splitlines()
            ret=[row.split(' ',1)[1] for row in words]
            v=[row.split(' ',2)[2] for row in vecs if row.startswith('R ')]
            expected=(sha((path/f'{name}.elf').read_bytes()),
                      sha(('\n'.join(ret)+'\n').encode()),
                      sha(('\n'.join(v)+'\n').encode()))
            check(shapes.setdefault(name,expected)==expected,f)
            check(fields['retired']==f'{len(ret)},0',fields)
            check(fields['traps']==('2,0' if name=='delta-restart' else '0,0'),fields)
            (active,uses),=re.findall(r'^estuary mode=(\d+) late=(\d+),0$',log,re.M)
            check(int(active)==late,name)
            cases.append(dict(guest=name,memory=mode,late=late,retired=len(ret),vector=len(v),
                             cycles=fields['cycles'],captures=uses,traps=fields['traps'].split(',')[0],
                             elf=expected[0],stream=expected[1],payload=expected[2]))
            if name=='delta-round':
                masks=Counter(int(s.split()[6],16) for s in words if int(s.split()[4],16)==0x00101473)
                check(sum(masks.values())==1200, masks)
                stats.extend(dict(memory=mode,late=late,flags=k,count=n) for k,n in sorted(masks.items()))
            if name=='delta-rates' and mode=='direct':
                buf=io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rates(path/'delta-rates.elf',f.with_suffix('.trace'))
                for row in buf.getvalue().splitlines():
                    kind,op,pattern,n,_,_,span,_,counts=row.split(maxsplit=8)
                    gaps.append(dict(late=late,form=kind,op=op,pattern=pattern,n=n,span=span,gaps=counts))
check(len(gaps)==40 and len(cases)==16,'coverage')
dump('half',cases)
dump('spacing',gaps)
dump('exceptions',stats)
