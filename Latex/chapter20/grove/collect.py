"""Reduce completed Grove8 runs to portable instruction and edge counts."""
from argparse import ArgumentParser
from csv import DictReader
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from confluence.collect import CASES, fields, line, require, save
from fold.collect import gu, solo


def branch(log, policy, timed=False):
    row = fields(line(log, f'grove h=0 policy={policy} timed={int(timed)} '))
    require(row.pop('h')=='0' and row.pop('policy')==str(policy)
            and row.pop('timed')==str(int(timed)), 'direction switch')
    if timed:
        # Edge-wide pulses are recorded only for the whole job. They have
        # no defined slot in a partially timed retirement group.
        for field in ('trained','repaired'):
            require(row.pop(field)=='0',field)
    return row


def directed(root):
    for mem in ('direct','cached'):
        for mask in (0,3):
            path = root/f'{mem}-{mask}'
            elf = sha256((path/'branch_history.elf').read_bytes()).hexdigest()
            for policy in range(3):
                for wait in (0,5):
                    file = path/f'branch_history-g{policy}-w{wait}.log'
                    raw = file.read_text()
                    events = file.with_suffix('.trace').read_text().splitlines()
                    data = solo(file,mask,mask)
                    require(len(events)==int(data['retired']),file)
                    stream = '\n'.join(' '.join(x.split()[1:]) for x in events).encode()
                    yield dict(grove=policy,wait=wait,elf=elf,stream=sha256(stream).hexdigest(),
                               **data,**branch(raw,policy))


def cold(fir, pilot, verified):
    for name in ('fir','coremark'):
        elf = sha256((verified/name/'code.elf').read_bytes()).hexdigest()
        for mask,policy in [(0,0),(0,1),(0,2)]+([(3,2)] if name=='fir' else []):
            if name=='fir':
                file = fir/f'{mask}-{mask}-{policy}.log'
            else:
                folder = pilot/f'grove-build-c-g{policy}f0w0t0b0'
                require((folder/'pass.rc').read_text().strip()=='0',folder)
                settings = (folder/'config').read_text().splitlines()
                require(elf==settings[1].split()[0] and f'SUMMIT_GROVE={policy}' in settings,folder)
                file = folder/'rtl.log'
            raw = file.read_text()
            r = solo(file,mask,mask)
            require(line(raw,'matched=')=='matched='+r['retired'],file)
            yield dict(program=name,grove=policy,elf=elf,**r,**branch(raw,policy))


def replay(root):
    for case in CASES:
        with (root/(case+'.csv')).open() as f:
            for row in DictReader(f):
                yield dict(case=case,**row)


def launch(folder,images,policy,r,m,case):
    g,h,d = gu(folder,images,r,m,case)
    text = (folder/'rtl.log').read_text()
    complete = branch(text,policy)
    timed = branch(text,policy,True)
    return (dict(grove=policy,**g), dict(grove=policy,traps=fields(line(text,'hart=0 '))['traps'],**h,**complete),
            [dict(grove=policy,**item) for item in d],
            dict(grove=policy,policy=r,mask=m,case=case,**timed))


def launches(root,images,out):
    groups,threads,traffic,outcomes = [],[],[],[]
    def one(tag,policy,r,m,case):
        g,h,d,o = launch(root/tag/f'1-{case}',images,policy,r,m,case)
        groups.append(g)
        threads.append(h)
        traffic.extend(d)
        outcomes.append(o)
        return int(g['makespan'])
    cost = {i:sum(one(f'local-{i}',i,0,0,case) for case in CASES) for i in range(3)}
    selected = min((1,2),key=cost.get)
    for case in CASES:
        one(f'cumulative-{selected}',selected,2,3,case)
    for name,rows in [('groups',groups),('threads',threads),('demand',traffic),('timed',outcomes)]:
        save(out,name,rows)


def small(qa,fir,pilot,verified,model,out):
    save(out,'directed',list(directed(qa)))
    save(out,'cold',list(cold(fir,pilot,verified)))
    save(out,'model',list(replay(model)))


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    for name in ('qa','fir','pilot','verified','model','timed','images','out'):
        p.add_argument('--'+name,required=True,type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    small(a.qa,a.fir,a.pilot,a.verified,a.model,a.out)
    launches(a.timed,a.images,a.out)
