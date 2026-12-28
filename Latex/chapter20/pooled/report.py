"""Reconcile two copies of each GU100 input without adding instantaneous IPCs."""
import csv
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from intervals.report import SEEDS, WRITERS, table, training, require, verify as solo

CONTROLS = 'image preset source prefer gu linked crc'.split()
HART = ('hart timed first last clocks timed_branches timed_wrong whole_retired '
        'wholeBranches wholeWrong wholeTrained issue redirects replay retries').split()
DECISIONS = 'multi missEdges firstWrong selectedWrong changed'.split()
GROUP = 'work makespan whole mixed noRetire retireTen issueTen zeroSlots partialSlots'.split()


def number(row):
    strings = ['image', 'preset', 'source', 'gu', 'linked', 'crc']
    return {k: int(v) if v and k not in strings else v for k, v in row.items()}


def cohorts():
    return {r['case']: r for r in table(HERE.parent / 'confluence/groups.csv')
            if r['mode'] == 'cached' and r['harts'] == '2'}


def validate(records, groups, one, pair):
    cases = {(seed, p) for seed in SEEDS for p in WRITERS}
    gx = {(a['image'], a['prefer']): a for a in groups}
    hx = {(a['image'], a['prefer'], a['hart']): a for a in records}
    require(len(gx) == len(groups) and set(gx) == cases, 'group keys')
    require(len(hx) == len(records) and set(hx) == {(*k, h) for k in cases for h in (0, 1)},
            'hart keys')
    for key, group in gx.items():
        seed, pref = key
        old, prior = one[key], pair[seed]
        require(group['gu'] == prior['source'] and group['linked'] == prior['image'],
                'two-hart executable')
        require(all(group[k] == old[k] for k in CONTROLS if k != 'linked'), 'solo control')
        a, b = (hx[seed, pref, h] for h in (0, 1))
        for row in (a, b):
            require(all(row[k] == group[k] for k in CONTROLS), 'hart identity')
            require(row['timed'] == old['timed'] and row['timed_branches'] == old['timed_branches'],
                    'work per hart')
            require(0 < row['first'] <= row['last'] <= group['whole'] and
                    row['last'] - row['first'] + 1 == row['clocks'], 'hart interval')
            require(row['whole_retired'] >= row['timed'] and row['timed'] <= 10 * row['clocks'],
                    'hart counts')
            training(row)
        require(group['work'] == a['timed'] + b['timed'] == int(prior['timed']), 'useful work')
        span = max(a['last'], b['last']) - min(a['first'], b['first']) + 1
        require(group['makespan'] == span and group['work'] <= 10 * span, 'envelope')
        require(0 < group['mixed'] <= group['whole'], 'mixed issue')
        require(0 <= group['issueTen'] <= group['whole'], 'full issue')
        partial = group['whole'] - group['retireTen'] - group['noRetire']
        require(min(partial, group['retireTen'], group['noRetire']) >= 0, 'retirement')
        require(partial <= group['partialSlots'] <= 9 * partial, 'nonempty groups')
        require(group['zeroSlots'] == 10 * group['noRetire'] and
                group['zeroSlots'] + group['partialSlots'] + a['whole_retired'] + b['whole_retired']
                == 10 * group['whole'], 'retirement slot identity')
        require(10 * group['issueTen'] <= a['issue'] + b['issue'] <= 10 * group['whole'], 'issues')
    for seed in SEEDS:
        require(all(gx[seed, -1][k] == gx[seed, 0][k] for k in GROUP), 'control clocks')
        for h in (0, 1):
            require(all(hx[seed, -1, h][k] == hx[seed, 0, h][k] for k in HART),
                    'control behavior')
    return gx, hx


def metrics(group, harts, single):
    span, solo_cycles = group['makespan'], single['clocks']
    a, b = harts
    rates = [x['timed'] / x['clocks'] for x in harts]
    slow = [x['clocks'] / solo_cycles for x in harts]
    return dict(ipc=group['work'] / span, speedup=2 * solo_cycles / span,
                ipc0=rates[0], ipc1=rates[1], slow0=slow[0], slow1=slow[1],
                finish_skew=abs(a['last'] - b['last']),
                fairness=sum(rates)**2 / (2 * sum(x*x for x in rates)))


def panel(groups, harts, one):
    out = [r'\begin{tabular}{@{}llrrrrr@{}}\hline',
           r'Seed & Writer & Span & IPC 0 & IPC 1 & Aggregate & Speedup\\\hline']
    for seed, letter in zip(SEEDS, ('P', 'V')):
        for p in (0, 1):
            g = groups[seed, p]
            m = metrics(g, [harts[seed, p, h] for h in (0, 1)], one[seed, p])
            row = [letter, WRITERS[p], f"{g['makespan']:,}"]
            row += [f'{m[k]:.4f}' for k in ('ipc0', 'ipc1', 'ipc', 'speedup')]
            out.append(' & '.join(row) + r'\\')
        out.append(r'\hline')
    return '\n'.join(out + [r'\end{tabular}', ''])


def earlier(groups):
    """Align earlier two-context runs using the same launcher and guest, by seed."""
    results = {}
    for folder, label, mode in [('confluence', 'Crest Twin', 'static'),
                                ('confluence', 'Confluence RAM', 'direct'),
                                ('confluence', 'Confluence cached', 'cached'),
                                ('relay', 'Relay8 both', 'cached')]:
        records = [r for r in table(HERE.parent / folder / 'groups.csv')
                   if r['mode'] == mode and r['harts'] == '2']
        require(len(records) == 2 and {r['case'] for r in records} == set(SEEDS), 'older seeds')
        pair = {}
        for r in records:
            seed = r['case']
            ref = groups[seed, 0]
            require(r['source'] == ref['gu'] and r['image'] == ref['linked'] and
                    int(r['timed']) == ref['work'], 'pair workload')
            require(folder != 'relay' or r['policy'] == '3', 'Relay options')
            span = int(r['makespan'])
            require(span > 0 and abs(ref['work']/span - float(r['ipc'])) < 5.1e-10, 'prior rate')
            pair[seed] = span
        results[label] = pair
    for writer, label in [(-1, 'Harbor10'), (0, 'Cairn10 First'), (1, 'Cairn10 Miss')]:
        results[label] = {tag: groups[tag, writer]['makespan'] for tag in SEEDS}
    return results


def timeline(groups):
    lines = [r'\begin{tabular}{@{}lrrrr@{}}\hline',
             r'Two active harts & P clocks & P IPC & V clocks & V IPC\\\hline']
    for name, clocks in earlier(groups).items():
        if name in ('Confluence RAM', 'Harbor10'):
            lines.append(r'\hline')
        row = [name]
        for tag in SEEDS:
            span = clocks[tag]
            row += [f'{span:,}', f"{groups[tag, 0]['work']/span:.4f}"]
        lines.append(' & '.join(row) + r'\\')
    return '\n'.join(lines + [r'\hline\end{tabular}', ''])


def verify(write=False):
    one = solo()
    runs = list(map(number, table(HERE / 'harts.csv')))
    groups = list(map(number, table(HERE / 'pairs.csv')))
    g, h = validate(runs, groups, one, cohorts())
    for name, text in [('pairs', panel(g, h, one)), ('timeline', timeline(g))]:
        dest = HERE / (name + '.tex')
        if write:
            dest.write_text(text)
        require(text == dest.read_text(), 'stale SMT panel ' + name)
    return {k: metrics(v, [h[k + (i,)] for i in (0, 1)], one[k]) for k, v in g.items()}


if __name__ == '__main__':
    for key, row in verify('--write' in sys.argv).items():
        print(*key, row)
