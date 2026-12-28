"""Recompute scalar floating-point memory demand from original RV64GC Spike logs."""
from collections import Counter
import csv
from functools import lru_cache
import hashlib
from pathlib import Path
import sys

NAMES = ('c.fld','c.fsd','flh','fsh','flw','fsw','fld','fsd')
RAW = {0x1007:'flh', 0x1027:'fsh', 0x2007:'flw', 0x2027:'fsw',
       0x3007:'fld', 0x3027:'fsd'}
C = {0x2000:'c.fld', 0x2002:'c.fld', 0xa000:'c.fsd', 0xa002:'c.fsd'}


@lru_cache(maxsize=16384)
def identify(token):
    if not token.startswith(b'(0x') or token[-1:] != b')':
        raise ValueError(token)
    insn = int(token[1:-1], 16)
    if insn & 3 == 3:
        return RAW.get(insn & 0x707f)
    return C.get(insn & 0xe003)


def measure(location, row):
    program = row['program']
    limit = int(row['retired'])
    folder = location / program
    if hashlib.sha256((folder/'code.elf').read_bytes()).hexdigest() != row['image']:
        raise ValueError(program + ' image')
    h = hashlib.sha256()
    n = 0
    counts = Counter()
    with (folder/'ref').open('rb') as source:
        for line in source:
            h.update(line)
            if n < limit and line.startswith(b'core') and b'(0x' in line:
                cols = line.split()
                if cols[1] != b'0:' or cols[2] != b'3':
                    raise ValueError(program + ' unexpected context')
                counts[identify(cols[4])] += 1
                n += 1
                if n == limit and not (b'mem 0x' in line and int(cols[-1],16) == 1):
                    raise ValueError(program + ' publication')
    if n != limit or h.hexdigest() != row['reference']:
        raise ValueError(program + ' trace or stopping point')
    return dict(program=program, retired=n, **{op:counts[op] for op in NAMES})


def read(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def verify(base, lab):
    rows = read(lab/'manifest.csv')
    expected = read(lab/'transfers.csv')
    if not len(expected) == len(rows) == len({r['program'] for r in rows}) == 22:
        raise ValueError('programs')
    total = active = retired = 0
    for row, want in zip(rows,expected):
        actual = measure(base,row)
        if {k:str(v) for k,v in actual.items()} != want:
            raise ValueError(actual)
        traffic = sum(actual[key] for key in NAMES)
        active += traffic > 0
        total += traffic
        retired += actual['retired']
        print(actual['program'], actual['retired'], traffic, flush=True)
    print(len(rows), retired, active, total)
    if (retired,active,total) != (54836398,5,175007):
        raise ValueError('totals')


if __name__ == '__main__':
    verify(Path(sys.argv[1]), Path(__file__).resolve().parent)
