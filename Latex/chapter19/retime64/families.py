"""Supplement the unchanged mapped STA run with disjoint register capture sets."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys

FAMILIES = {
    'prediction': 'history speculate speculative table',
    'fetch': 'fetch qHead qTail queue count stack',
    'rename': 'rename maps stacks free dispatchedStack',
    'dispatch': 'entries tail',
    'retire': 'head used recycle halted trap',
    'selection': 'ex exValid fields pos useZero',
    'pending': 'pending haveA haveB replay',
    'wake': 'ready initialized',
    'write': 'prf staged',
    'completion': 'done saved result',
    'address': 'ticket k t r',
    'store': 'addressValid address dataValid size valid payload sqHead sqTail',
    'response': 'response validNext key hit tag',
    'product': 'execution mk mv mt',
    'steer': 'redirect cut',
}


def run(deck, mapped, out):
    sys.path.insert(0, str(deck.resolve()))
    from budget import extract
    regs = json.loads((mapped/'registers.json').read_text())
    lookup = {name:f for f,names in FAMILIES.items() for name in names.split()}
    groups = {}
    for cell, q in regs.items():
        prefix = re.split(r'[._\[]', q, maxsplit=1)[0]
        target = lookup.get(prefix, 'other')
        groups.setdefault(target, []).append(cell)
    out.mkdir(parents=True, exist_ok=False)
    for group, cells in groups.items():
        (out/(group+'.cells')).write_text(' '.join(cells))
    with (out/'sta.log').open('w') as log:
        subprocess.run(['sta', '-threads', '2', '-no_init', '-exit', deck.resolve()/'budget.tcl'],
                       cwd=out, env=dict(os.environ, design=str(mapped.resolve())),
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    if ('Budgets complete' not in (out/'sta.log').read_text() or
            (out/'r2r.rpt').read_bytes() != (mapped/'r2r.rpt').read_bytes()):
        raise ValueError('Incomplete register coverage or changed R2R')
    with (out/'families.csv').open('w') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('core group count launch capture arcs fanout buffers buffers_ps cell cell_ps cell_fanout cq_ps comb_ps setup_ps period_ps'.split())
        for g,cells in sorted(groups.items()):
            row = extract(out/(g+'.rpt'), regs)
            w.writerow([mapped.name,g,len(cells),*row[:-1]])
            print(mapped.name, g, len(cells), *row[:3], row[-2])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('deck','mapped','out'):
        p.add_argument(key,type=Path)
    a = p.parse_args()
    run(a.deck, a.mapped, a.out)
