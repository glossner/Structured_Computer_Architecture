"""Validate retirement spacings and separate whole-program port comparisons."""
from pathlib import Path
import csv
import sys

ROOT = Path(__file__).resolve().parent
IMAGES = {
    'coremark': ('f5c06e6dbac570f70964c4671e32a4c5aad59fdca82ede869a1111f4294f0f6f', 405020),
    'fir': ('d5986bf4cf5daff2c55744e29872bf2af0cb9dfc528d387e50293a849a153a59', 36696),
}
MODES = [('2', '0', '0'), ('1', '3', '1')]


def read(name):
    with (ROOT/(name+'.csv')).open(newline='') as f:
        return list(csv.DictReader(f))


def need(ok, key):
    if not ok:
        raise ValueError(key)


def rates(control, two, four):
    tables = [{r['operation']: r for r in rows} for rows in (control, two, four)]
    need(all(len(t) == len(r) == 32 for t,r in zip(tables,(control,two,four))), 'rate matrix')
    baseline = tables[0]
    for i,t in enumerate(tables):
        need(t.keys() == baseline.keys(), 'operation set')
        for op,r in t.items():
            need(all(r[k] == baseline[op][k] for k in ('elf_sha256','matched','ops_per_group')), op)
            if op.startswith('mul'):
                group, dep = (2 if i == 1 else 1), (5 if not i else (3 if 'h' in op else 2))
                full = 0 if i == 1 else 64
            elif op.startswith(('div','rem')):
                group = dep = 5 if i else (33 if op.endswith('w') else 65)
                full = 64
            else:
                need(r == baseline[op], op)
                continue
            need(r['group_gaps'] == f'63x{group}' and r['chain_gaps'] == f'63x{dep}', op)
            need(int(r['full_groups']) == full, op)
            need(r['independent_rate'] == f"{int(r['ops_per_group'])/group:.8f}", op)
    return tables


def programs(rows):
    idx = {}
    for r in rows:
        key = r['program']
        m = (r['grove'], r['fold'], r['weave'])
        n = int(r['ports'])
        need(key in IMAGES and (r['elf'],int(r['retired'])) == IMAGES[key], key)
        need(m in MODES and n in (2,4), m)
        need(int(r['cycles']) > 0 and 0 < int(r['grants']) <= 10*int(r['cycles']), key)
        idx[m,key,n] = int(r['cycles'])
    need(len(rows) == len(idx) == 8, 'paired runs')
    return idx


def panels(idx):
    lines = [r'\begin{center}\small', r'\begin{tabular}{llrrrr}\hline',
             r'G/F/W & Guest & Retired & Two & Four & Saved\\ \hline']
    for m in MODES:
        for key,(_,n) in IMAGES.items():
            a,b = idx[m,key,2], idx[m,key,4]
            name = 'CoreMark' if key == 'coremark' else 'FIR'
            lines.append(f"{'/'.join(m)} & {name} & {n:,} & {a:,} & {b:,} & " +
                         rf'\({a-b:,}\)\\')
    return '\n'.join(lines + [r'\hline\end{tabular}',r'\end{center}'])+'\n'


def verify(write=False):
    rates(read('../estuary/rates'), read('two'), read('four'))
    idx = programs(read('short'))
    need([idx[m,p,2]-idx[m,p,4] for m in MODES for p in IMAGES] == [73,750,-6,750], 'savings')
    table = panels(idx)
    dst = ROOT/'panels.tex'
    if write:
        dst.write_text(table)
    need(dst.read_text() == table,'regenerate the comparison')
    print('Rapids10 checked 32 rate triples and eight whole programs.')


if __name__ == '__main__':
    verify('--write' in sys.argv)
