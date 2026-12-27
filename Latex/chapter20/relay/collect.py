"""Collect public counters only. Never distribute workload binaries or instruction logs."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import csv
import sys

CH = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CH))
from confluence.collect import extract, fields, line, require, save


def guess(log, h, policy):
    row = fields(line(log, f'relay h={h} '))
    require(row.pop('policy') == str(policy) and row.pop('h') == str(h), 'policy')
    return row


def solo(file, policy):
    text = file.read_text()
    s = fields(line(text, 'shared mode='))
    c = fields(line(text, 'hart=0 '))
    require(s['exit'] == s['visible'] == '1' and s['check'] == '0' and
            s['retired'] == c['retired'] + ',0' and c['cycles'] == s['cycles'], file)
    return dict(mode=s['mode'], policy=policy, **c, **guess(text, 0, policy))


def fault_witness(log, rows):
    """Short synthetic example only. Check both younger effects and the trap."""
    entries = log.read_text()
    retry, = [fields(row) for row in entries.splitlines()
              if row.startswith('replay ') and fields(row).get('slot')=='0']
    trap = fields(line(entries,'trap h0 '))
    def writes(pc):
        return [(int(r[0]),int(r[6],16)) for r in rows if int(r[3],16)==pc]
    loads = writes(0x8000003c)
    require(len(loads)==32 and all(v==0 for _,v in loads), 'training values')
    sentinel = writes(0x80000038)[-1]
    handler = writes(0x80000058)[0]
    require(writes(0x80000074)[0][1]==int(trap['pc'],16), 'saved PC')
    require(writes(0x80000064)[0][1]==int(trap['tval'],16)==int(retry['addr'],16),'address')
    require(handler[1]==int(trap['cause'],16) and retry['write']=='0','load fault')
    require(len(writes(0x80000044))==32,'younger store retired')
    return dict(training=len(loads), last_ok=loads[-1][0], fault_pc=trap['pc'],
                replay=int(retry['cycle']), sentinel_at=sentinel[0], old_value=hex(sentinel[1]),
                trap=int(trap['cycle']), cause=trap['cause'], address=trap['tval'],
                handler=handler[0], store_value=writes(0x80000090)[0][1])


def directed(root, out):
    witness = []
    rows = []
    for mem in ['direct', 'cached']:
        for folder in root:
            base = folder / mem
            for log in sorted(base.glob('*.log')):
                name, wait, policy = log.stem.split('-')
                stats = solo(log, policy)
                body = [r.split() for r in log.with_suffix('.trace').read_text().splitlines()]
                require(len(body) == int(stats['retired']), log)
                if (name,mem,wait,policy)==('trained_fault','direct','0','1'):
                    witness.append(fault_witness(log,body))
                # Strip only the clock column. Include privilege, PC, encoding,
                # destination and flags at every architectural boundary.
                events = '\n'.join(' '.join(r[1:]) for r in body).encode()
                rows.append(dict(test=name, wait=wait, **stats,
                                 elf=sha256((base/(name+'.elf')).read_bytes()).hexdigest(),
                                 stream=sha256(events).hexdigest()))
    require(len(rows) == 96, 'expected six tests under all policy, memory and wait selections')
    require(len(witness)==1, 'one precise fault witness')
    save(out, 'fault', witness)
    save(out, 'directed', sorted(rows, key=lambda x: tuple(x[c] for c in ('test','mode','wait','policy'))))


def gu100(runs, images, out):
    groups, harts, requests = [], [], []
    for policy in range(4):
        for case in ('gzu', 'gzu-validation'):
            if not policy and case != 'gzu':
                continue
            for n in ([1, 2] if policy == 3 else [1]):
                folder = runs/str(policy)/f'cached-{n}-{case}'
                run, local, demand = extract(folder, images, 'cached', case, n)
                log = (folder/'rtl.log').read_text()
                groups.append(dict(policy=policy, **run))
                for r in local:
                    harts.append(dict(policy=policy, **r, **guess(log, r['hart'], policy)))
                requests.extend(dict(policy=policy, **d) for d in demand)
    for key, rows in [('groups',groups), ('threads',harts), ('demand',requests)]:
        save(out, key, rows)


def programs(runs, binaries, out):
    with (CH/'runs.csv').open() as f:
        names = {r['program']: r['elf_sha256'] for r in csv.DictReader(f)
                 if r['name'] == 'Control'}
    rows = []
    for name, elf in sorted(names.items()):
        code = binaries/name/'code.elf'
        require(sha256(code.read_bytes()).hexdigest() == elf, name)
        for policy in (range(4) if name == 'fir' else (0,3)):
            folder = runs/name/str(policy)
            require((folder/'pass.rc').read_text().strip() == '0', folder)
            log = folder/'rtl.log'
            row = solo(log, policy)
            require(fields(line(log.read_text(), 'matched='))['matched'] == row['retired'], folder)
            rows.append(dict(program=name, elf=elf, **row))
    save(out, 'classics', rows)


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path)
    p.add_argument('--directed', nargs='+', type=Path, help='roots containing direct/ and cached/')
    p.add_argument('--gu', nargs=2, type=Path, metavar=('RUNS','IMAGES'))
    p.add_argument('--classic', nargs=2, type=Path, metavar=('RUNS','IMAGES'))
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.directed:
        directed(a.directed, a.out)
    if a.gu:
        gu100(*a.gu, a.out)
    if a.classic:
        programs(*a.classic, a.out)
