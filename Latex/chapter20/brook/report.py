"""Keep graph kernel clocks separate from whole-guest cache activity."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from brook.collect import FIELDS, KINDS, MODES, NAMES, load


def require(ok, context):
    if not ok:
        raise ValueError(context)


def balance(r, kind):
    v = {f: int(r[kind+'_'+f]) for f in FIELDS}
    require(min(v.values()) >= 0, 'negative event')
    require(v['offers'] == v['busy'] + v['hit'] + v['allocated'], 'offers')
    require(v['allocated'] == sum(v[f] for f in FIELDS[4:10]), 'first use')
    require(v['dirty'] <= v['displaced'] <= v['allocated'], 'replacement')
    if r['mode'] not in ('combined', 'stride' if kind == 'stride' else 'indexed'):
        require(v['offers'] == 0, 'disabled policy')


def grouped(records, group, order, modes):
    require([(r[group], r['mode']) for r in records] ==
            [(key, mode) for key in order for mode in modes], 'comparison grid')
    for key in order:
        rows = [r for r in records if r[group] == key]
        for col in ('events', 'retired'):
            require(len({r[col] for r in rows}) == 1, (key, col))
        for r in rows:
            if r['mode'] in MODES:
                for k in KINDS:
                    balance(r, k)
        yield rows


def evidence(probes, graphs, guards):
    rows = []
    for group in grouped(probes, 'probe', NAMES, MODES):
        name = group[0]['probe']
        values = [int(r['cycles']) for r in group]
        require(min(values) > 0, 'probe clocks')
        rows.append((name, int(group[0]['retired']), *values))
    expect = []
    for key, vals in [('free', (75,20,20,15,0)), ('device', (75,20,20,14,1)),
                      ('cancel', (58,20,0,0,0))]:
        for w in (0,5):
            expect.append((key+'-'+str(w), *vals))
    require([(r['case'], *(int(r[f]) for f in
              ('retired','returned','trained','offers','blocked'))) for r in guards] == expect,
            'guard or rollback')
    modes = ('reach8', 'reach10', *MODES)
    for group in grouped(graphs, 'nodes', ('256','2048'), modes):
        for col in ('edges','parents','firstIndex','endIndex','elf','begin','stop','instructions'):
            require(len({r[col] for r in group}) == 1, col)
        for r in group:
            n, cycles = int(r['instructions']), int(r['cycles'])
            require(0 < int(r['firstIndex']) < int(r['endIndex']) < int(r['retired'])
                    and n == int(r['endIndex']) - int(r['firstIndex']), 'instruction range')
            require(0 < int(r['first']) <= int(r['last']) <= int(r['whole'])
                    and cycles == int(r['last']) - int(r['first']) + 1, 'clock range')
            require(r['ipc'] == f'{n/cycles:.9f}', 'IPC')
        require(group[1]['cycles'] == group[2]['cycles'] and
                group[1]['whole'] == group[2]['whole'], 'disabled control')
        rows.append(('BFS '+group[0]['nodes'], n, *(int(r['cycles']) for r in group[2:])))
    return rows


def panel(rows):
    lines = [r'\begin{center}\small', r'\begin{tabular}{lrrrrr}\hline',
             r'Interval & Retired & Off & Stride & Indexed & Both\\ \hline']
    for label, *counts in rows:
        lines.append(label + ' & ' + ' & '.join(f'{n:,}' for n in counts) + r'\\')
    return '\n'.join(lines+[r'\hline\end{tabular}',r'\end{center}'])+'\n'


def verify(write=False):
    result = panel(evidence(*(load(ROOT / (k+'.csv')) for k in ('probes','graph','guards'))))
    p = ROOT/'panels.tex'
    if write:
        p.write_text(result)
    require(p.read_text() == result, 'stale Brook table')
    print('Brook10 verified twelve probes, six safeguards and twelve traversal windows.')


if __name__ == '__main__':
    verify('--write' in sys.argv)
