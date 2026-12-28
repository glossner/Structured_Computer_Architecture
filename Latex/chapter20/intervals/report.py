"""Check the full GU100 timing boundary, counters and retirement budget."""
import csv
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SEEDS = ('gzu', 'gzu-validation')
WRITERS = {-1: 'Harbor', 0: 'First', 1: 'Miss'}
RTL = {'harbor10': '617f68c49292d3680aa2a6f8c1a78a9e73b9f4f9',
       'cairn10': '636338a4535fe6aef8b4870fb1dc1e18ec56f1cf'}
KEYS = 'preset source image gu linked crc prefer'.split()
COUNTS = ('timed first last clocks timed_branches timed_wrong whole_retired whole '
          'wholeBranches wholeWrong wholeTrained noRetire retireTen zeroSlots partialSlots '
          'issue issueTen redirects retries replay full lsq peak peakReady '
          'roi_live_sum roi_live_full roi_loads_sum roi_loads_full roi_stores_sum roi_stores_full').split()
DECISIONS = 'multi missEdges firstWrong selectedWrong changed'.split()


def require(ok, why):
    if not ok:
        raise ValueError(why)


def table(path):
    with path.open() as source:
        return list(csv.DictReader(source))


def control():
    return {r['image']: r for r in table(HERE.parent / 'suite/products.csv')
            if r['preset'] == 'rapids10'}


def training(r):
    """Count conditional instructions, clocks with errors and training writes separately."""
    require(0 <= r['timed_wrong'] <= r['timed_branches'] <= r['wholeBranches'], 'branch count')
    require(0 <= r['wholeWrong'] - r['timed_wrong'] <= r['wholeBranches'] - r['timed_branches'],
            'errors outside the interval')
    require(0 < r['wholeTrained'] <= r['wholeBranches'] <= r['whole_retired'], 'one grant per group')
    if r['prefer'] == -1:
        require(all(r[k] == '' for k in DECISIONS), 'no priority meters on Harbor')
        return
    require(0 <= r['firstWrong'] <= r['missEdges'] <= r['wholeWrong'], 'error clocks')
    require(0 <= r['changed'] <= r['multi'] <= r['wholeTrained'], 'eligible grant')
    require(r['missEdges'] <= r['wholeTrained'], 'eligible error')
    require(r['selectedWrong'] == r['firstWrong'] + r['changed'], 'moved grant')
    require(r['selectedWrong'] == r['missEdges' if r['prefer'] else 'firstWrong'], 'priority')


def validate(records, prior):
    by_key = {}
    for src in records:
        require(list(src) == KEYS + COUNTS + DECISIONS, 'columns')
        r = {k: (int(v) if (k in COUNTS + DECISIONS and v != '') or k == 'prefer' else v)
             for k, v in src.items()}
        name, p = r['image'], r['prefer']
        require(name in SEEDS and p in WRITERS, 'configuration')
        require((name, p) not in by_key, 'duplicate')
        require(r['preset'] == ('harbor10' if p == -1 else 'cairn10') and
                r['source'] == RTL[r['preset']], 'source')
        require(all(str(r[k]) == prior[name][k] for k in
                    ('gu', 'linked', 'crc', 'timed', 'timed_branches', 'whole_retired')), 'same work')
        require(0 < r['first'] < r['last'] <= r['whole'], 'endpoints')
        require(r['clocks'] == r['last'] - r['first'] + 1, 'inclusive interval')
        require(all(r[k] >= 0 for k in COUNTS), 'nonnegative counts')
        require(r['timed'] <= 10 * r['clocks'], 'timed retirement')
        training(r)
        require(r['zeroSlots'] == 10 * r['noRetire'], 'empty edges')
        require(r['zeroSlots'] + r['partialSlots'] == 10 * r['whole'] - r['whole_retired'],
                'retirement slots')
        partial = r['whole'] - r['retireTen'] - r['noRetire']
        require(0 <= partial <= r['partialSlots'] <= 9 * partial, 'partial edges')
        require(10 * r['issueTen'] <= r['issue'] <= 10 * r['whole'], 'issue slots')
        require(r['peakReady'] <= r['peak'] <= 160, 'window')
        for key, limit in [('live', 160), ('loads', 96), ('stores', 64)]:
            full = r['roi_' + key + '_full']
            total = r['roi_' + key + '_sum']
            require(limit * full <= total <= limit * full + (limit - 1) * (r['clocks'] - full)
                    and full <= r['clocks'], 'timed occupancy')
        by_key[name, p] = r
    require(len(by_key) == len(SEEDS) * len(WRITERS), 'missing run')
    for name in SEEDS:
        require(all(by_key[name, -1][k] == by_key[name, 0][k] for k in COUNTS),
                'cumulative control changed')
    return by_key


def panel(data):
    text = [r'\begin{tabular}{@{}llrrrr@{}}\hline',
            r'Seed & Writer & Clocks & IPC & Errors & Errors/kI\\\hline']
    for name, seed in zip(SEEDS, ('P', 'V')):
        for p, writer in WRITERS.items():
            r = data[name, p]
            work, clocks, errors = (r[k] for k in ('timed', 'clocks', 'timed_wrong'))
            text.append(' & '.join([seed, writer, f'{clocks:,}', f'{work/clocks:.5f}',
                                    f'{errors:,}', f'{1000*errors/work:.3f}']) + r'\\')
        text.append(r'\hline')
    return '\n'.join(text + [r'\end{tabular}', ''])


def verify(write=False):
    data = validate(table(HERE / 'solo.csv'), control())
    tex = panel(data)
    dest = HERE / 'results.tex'
    if write:
        dest.write_text(tex)
    require(dest.read_text() == tex, 'stale results')
    return data


if __name__ == '__main__':
    checked = verify('--write' in sys.argv)
    for case in SEEDS:
        a, b = (checked[case, i] for i in (0, 1))
        print(case, 'clocks saved', a['clocks'] - b['clocks'],
              'fewer timed direction errors', a['timed_wrong'] - b['timed_wrong'])
