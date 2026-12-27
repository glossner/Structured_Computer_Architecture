"""Audit translated execution counters and the interrupted architectural prefix."""
from hashlib import sha256
from pathlib import Path
import csv
import sys


PROGRAMS = ('sv48', 'atlas-alias', 'atlas-remap', 'atlas-pmp', 'atlas-tor', 'atlas-revoke')


def need(ok, detail):
    if not ok:
        raise ValueError(detail)


def write(path, records):
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, list(records[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(records)


def fields(s):
    return dict(t.split('=', 1) for t in s.split() if '=' in t)


def read(base, elf):
    text = base.with_suffix('.log').read_text().splitlines()

    def one(prefix):
        line, = (s for s in text if s.startswith(prefix))
        return fields(line)

    status = one('shared mode=')
    need(status['exit'] == status['visible'] == '1', base)
    stats = one('hart=0 ')
    counts = one('atlas h=0 ')
    del counts['h']
    traps = [fields(s) for s in text if s.startswith('trap h0 ')]
    need(len(traps) == int(stats['traps']), base)
    digest = sha256()
    rows = []
    for line in base.with_suffix('.trace').read_bytes().splitlines(keepends=True):
        digest.update(line.split(b' ', 1)[1])
        rows.append(line.decode().split())
    need(len(rows) == int(stats['retired']) and rows, base)
    clocks = [int(r[0]) for r in rows]
    need(sorted(clocks) == clocks and max(clocks) <= int(stats['cycles']), base)
    data = dict(elf=sha256(elf.read_bytes()).hexdigest(), events=digest.hexdigest(),
                cycles=stats['cycles'], retired=stats['retired'], **counts)
    footprint = '|'.join('/'.join(r[k] for k in ('pc','cause','tval')) for r in traps)
    return dict(**data, faults=footprint), rows, traps


def prefix(folder, wait):
    base = folder / f'alias-256-{wait}'
    data, rows, traps = read(base, base.with_suffix('.elf'))
    trap, = traps
    pc = int(trap['pc'], 16)
    # Fixed linked body of 384 uncompressed add/store/add groups.
    begin, end = 0x800000b8, 0x800012b8
    indices = [i for i, r in enumerate(rows) if begin <= int(r[3], 16) < end]
    need([int(rows[i][3], 16) for i in indices] == list(range(begin, end, 4)), 'lost PC')
    need(all(rows[i][2] == '1' for i in indices), 'guest privilege')
    n = (pc-begin)//4
    need(begin < pc < end and (pc-begin)%4 == 0, 'interrupted PC')
    before, after = indices[n-1], indices[n]
    handler = rows[before+1:after]
    need(len(handler) == 8 and handler[-1][4] == '30200073' and
         all(r[2] == '3' for r in handler), 'machine handler')
    need(int(rows[before][0]) <= int(trap['cycle']) < int(rows[after][0]), 'trap order')
    values = {}
    for name in ('x29', 'x30', 'x31', 'x11'):
        v, = [int(r[6],16) for r in handler if r[5] == name]
        values[name] = v
    return dict(wait=wait, **data, pc=trap['pc'], prefix=n, clock=trap['cycle'], **values)


def collect(root, out):
    out.mkdir(exist_ok=True, parents=True)
    tests = root/'tests'
    records = []
    for program in PROGRAMS:
        for mode in ('direct','terrace'):
            for wait in (0,5):
                base = tests / f'{program}-{mode}-{wait}'
                data, _, _ = read(base, tests/(program+'.elf'))
                records.append(dict(program=program, mode=mode, wait=wait, **data))
    write(out/'access.csv', records)
    write(out/'prefix.csv', [prefix(root/'interrupt', w) for w in (0,5)])


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('collect.py RUNS OUT')
    collect(*map(Path,sys.argv[1:]))
