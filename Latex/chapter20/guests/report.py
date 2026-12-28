"""Compute the effect of a different training grant on 22 complete guests."""
from pathlib import Path
from statistics import geometric_mean
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from intervals.report import require, table

LIMIT = dict(live=160, unfinished=160, controls=160, loads=96, stores=64)
BASE = 'program prefer image reference'.split()
CORE = 'cycles retired issue redirects probes forwards retries replay'.split()
BRANCH = 'branches taken wrong localWrong scWrong fixed harmed'.split()
WRITES = 'edges multi missEdges firstWrong selectedWrong changed'.split()
EDGES = [k + s for k in ('grant', 'retire') for s in ('Zero', 'Ten', 'EmptySlots', 'PartialSlots')]
METERS = [k + '_' + s for k in LIMIT for s in ('sum', 'full', 'peak')]
FIELDS = BASE + CORE + BRANCH + WRITES + EDGES + METERS


def images():
    src = table(HERE.parent / 'fjord/manifest.csv')
    rows = {r['program']: r for r in src}
    require(len(rows) == len(src) == 22, 'image list')
    require(sum(int(r['retired']) for r in src) == 54836398, 'total work')
    return rows


def check(r, src):
    require(list(r) == FIELDS, 'whole-run fields')
    k, p = r['program'], r['prefer']
    require(p in (0, 1) and k in src, 'run')
    require(all(str(r[n]) == src[k][n] for n in ('image', 'reference', 'retired')), 'stream')
    require(all(r[n] >= 0 for n in FIELDS[len(BASE):]), 'negative count')
    c = r['cycles']
    require(0 < r['retired'] <= 10*c, 'whole work')
    for label, total in [('grant', 'issue'), ('retire', 'retired')]:
        zero, ten = r[label + 'Zero'], r[label + 'Ten']
        lost, partial = r[label + 'EmptySlots'], r[label + 'PartialSlots']
        require(lost == 10 * zero and lost + partial + r[total] == 10*c, 'slot identity')
        require(0 <= c - zero - ten <= partial <= 9*(c - zero - ten), 'partial slots')
    require(max(r[n] for n in ['taken','wrong','localWrong','scWrong']) <=
            r['branches'] <= r['retired'], 'conditionals')
    require(r['wrong'] + r['harmed'] == r['scWrong'] + r['fixed'] and
            r['fixed'] <= r['wrong'] and r['harmed'] <= r['scWrong'], 'corrector')
    require(r['firstWrong'] <= r['missEdges'] <= min(r['edges'], r['wrong']), 'error clocks')
    require(r['changed'] <= r['multi'] <= r['edges'] <= min(c, r['branches']), 'grant clocks')
    require(r['selectedWrong'] == r['firstWrong'] + r['changed'] ==
            r['missEdges' if p else 'firstWrong'], 'priority')
    for name, limit in LIMIT.items():
        n, f, peak = [r[name + '_' + s] for s in ('sum','full','peak')]
        require(f <= c and peak <= limit and (not f or peak == limit) and
                (peak < limit or f > 0) and peak <= n and
                limit*f <= n <= limit*f + min(limit-1, peak)*(c-f), 'occupancy')


def validate(rows, src):
    runs = {}
    for row in rows:
        r = {k: v if k in ('program', 'image', 'reference') else int(v) for k, v in row.items()}
        check(r, src)
        key = r['program'], r['prefer']
        require(key not in runs, 'duplicate run')
        runs[key] = r
    require(len(runs) == 2 * len(src), 'incomplete suite')
    for name in src:
        a, b = [runs[name, p] for p in (0, 1)]
        require(all(a[k] == b[k] for k in ('branches','taken')), 'same conditional stream')
    return runs


def stats(runs, p):
    group = [r for (name, writer), r in runs.items() if writer == p]
    total = {k: sum(r[k] for r in group) for k in CORE + BRANCH + WRITES + EDGES}
    total['ipc'] = total['retired'] / total['cycles']
    total['gm'] = geometric_mean(r['retired']/r['cycles'] for r in group)
    return total


def panel(runs, src):
    rows = [r'\begin{tabular}{@{}lrrrrr@{}}\hline',
            r'Guest & Retired & First & Miss & Saved & Grants moved\\\hline']
    for name in sorted(src):
        a, b = [runs[name, p] for p in (0, 1)]
        cols = [b['retired'], a['cycles'], b['cycles'], a['cycles']-b['cycles'], b['changed']]
        rows.append(' & '.join([name] + [f'{x:,}' for x in cols]) + r'\\')
    u, v = stats(runs, 0), stats(runs, 1)
    cols = [v['retired'], u['cycles'], v['cycles'], u['cycles']-v['cycles'], v['changed']]
    rows.extend([r'\hline', ' & '.join(['Total'] + [f'{x:,}' for x in cols]) + r'\\\hline',
                 r'\end{tabular}', ''])
    return '\n'.join(rows)


def verify(write=False):
    src = images()
    runs = validate(table(HERE / 'whole.csv'), src)
    dest, text = HERE / 'whole.tex', panel(runs, src)
    if write:
        dest.write_text(text)
    require(dest.read_text() == text, 'stale guest table')
    return runs


if __name__ == '__main__':
    data = verify('--write' in sys.argv)
    for policy in (0, 1):
        print(policy, stats(data, policy))
