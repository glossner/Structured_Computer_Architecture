"""Extract the width, walks, precise trap state and guest evidence for Terrace48."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from confluence.collect import fields, line, save, require


def walk(path, extended):
    for s in path.read_text().splitlines():
        if s.startswith('PASS '):
            yield dict(top=extended, mode=48 if s.startswith('PASS Sv48 ') else 39, **fields(s))


def collect(root, out):
    out.mkdir(parents=True,exist_ok=True)
    save(out,'walks',[row for bits in (39,48) for row in walk(root/f'sv{bits}.txt',bits)])
    trials=[]
    traps=[]
    for app,folder,name in [('alias','guest','guest'),('fault','faults','wide'),
                            ('reject','faults','short')]:
        v=root/folder
        digest=sha256((v/f'{name}.elf').read_bytes()).hexdigest()
        for w in (0,5):
            s=(v/f'{"wait" if app=="alias" else name}-{w}.log').read_text()
            stats=fields(line(s,'hart=0 '))
            require(stats['exit']=='1' and stats['stopped']=='0',app)
            matches=[t for t in s.splitlines() if t.startswith('matched=')]
            require(len(matches)==int(name!='short'),matches)
            compared=fields(matches[0])['matched'] if matches else 'NA'
            trials.append(dict(case=app,wait=w,elf=digest,compared=compared,**stats))
            traps.extend(dict(case=app,wait=w,**fields(t)) for t in s.splitlines()
                         if t.startswith('trap '))
    save(out,'trials',trials)
    save(out,'faults',traps)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    collect(a.root,a.out)
