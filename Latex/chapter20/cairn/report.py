"""Check training decisions against full guests. Keep Dijkstra's query separate."""
from pathlib import Path
import csv
import importlib.util
import sys

HERE = Path(__file__).resolve().parent
IMAGES = ('dijkstra', 'coremark', 'fir')
FIELDS = ('image policy prefer elf spike stream total whole first last work clocks branches taken '
          'wrong localWrong tageWrong scWrong fixed harmed provider alternate edges multi '
          'missEdges firstWrong selectedWrong changed').split()


def require(ok, why):
    if not ok:
        raise ValueError(why)


def table(path):
    with path.open() as src:
        return list(csv.DictReader(src))


def integer(row):
    text = ('image', 'elf', 'spike', 'stream')
    return {k: v if k in text else int(v) for k, v in row.items()}


def crosscheck(rows, manifest, previous):
    """Verify whole guests against their controls and each other."""
    require(len(rows) == len(IMAGES) * 4, 'number of settings')
    index = {(r['image'], r['policy'], r['prefer']): r for r in rows}
    expected = {(n, g, p) for n in IMAGES for g in (1, 2) for p in (0, 1)}
    require(set(index) == expected, 'missing or duplicate setting')
    for key, row in index.items():
        require(set(row) == set(FIELDS), 'unexpected columns')
        n, g, p = key
        control = index[n, 1, 0]
        for k in ('elf', 'spike', 'stream', 'total', 'work', 'branches', 'taken'):
            require(row[k] == control[k], (key, k))
        if n == 'dijkstra':
            prev, = [r for r in previous if r['core'] == 'harbor10' and int(r['policy']) == g]
            for old, new in (('retired', 'work'), ('reference', 'spike'), ('elf', 'elf'),
                             ('stream', 'stream'), ('total', 'total')):
                require(prev[old] == str(row[new]), (key, old))
            if not p:
                for old, new in (('first', 'first'), ('last', 'last'), ('cycles', 'clocks'),
                                 ('whole', 'whole'), ('wrong', 'wrong'), ('trained', 'edges')):
                    require(prev[old] == str(row[new]), (key, old))
            require(0 < row['first'] <= row['last'] < row['whole'], 'query endpoints')
            require(row['last'] - row['first'] + 1 == row['clocks'], 'inclusive span')
        else:
            ref, = [r for r in manifest if r['program'] == n]
            require((row['elf'], row['spike'], row['total']) ==
                    (ref['image'], ref['reference'], int(ref['retired'])), (key, 'input'))
            require(row['clocks'] == row['whole'] and row['work'] == row['total'] and
                    not row['first'] and not row['last'] and row['stream'] == '-', 'whole scope')
        require(0 < row['clocks'] and 0 < row['work'] <= 10 * row['clocks'], 'work')
        require(0 < row['branches'] <= row['total'] and
                0 <= row['taken'] <= row['branches'], 'conditionals')
        for k in ('wrong', 'localWrong', 'tageWrong', 'scWrong', 'provider'):
            require(0 <= row[k] <= row['branches'], k)
        require(0 <= row['alternate'] <= row['provider'], 'alternate')
        require(0 <= row['fixed'] <= row['tageWrong'] and
                0 <= row['harmed'] <= row['branches'] - row['tageWrong'], 'flips')
        require(row['tageWrong'] - row['fixed'] + row['harmed'] == row['scWrong'], 'SC errors')
        require(row['wrong'] == row['tageWrong' if g == 1 else 'scWrong'], 'live direction')
        require(0 <= row['multi'] <= row['edges'] <= min(row['branches'], row['whole']),
                'one per edge')
        require(row['edges'] + row['multi'] <= row['branches'] <=
                row['edges'] + 9 * row['multi'], 'branch group size')
        require(0 <= row['firstWrong'] <= row['missEdges'] <= min(row['wrong'], row['edges']),
                'error edges')
        require(row['missEdges'] - row['firstWrong'] <= row['multi'], 'younger error')
        require(row['selectedWrong'] == row['missEdges' if p else 'firstWrong'], 'priority')
        require(row['selectedWrong'] == row['changed'] + row['firstWrong'], 'grant changes')
    return index


def panel(index):
    tex = [r'\begin{tabular}{@{}llrrrrr@{}}\hline',
           r'Guest & Predictor & Writer & Clocks & Errors & Error edges & Moved\\ \hline']
    for n, title in zip(IMAGES, ('Query', 'CoreMark', 'FIR')):
        for g in (1, 2):
            for p in (0, 1):
                r = index[n, g, p]
                row = [title if g == 1 and not p else '',
                       ('TAGE' if g == 1 else 'TAGE-SC') if not p else '',
                       'Miss' if p else 'First']
                row += [f'{r[k]:,}' for k in ('clocks', 'wrong', 'missEdges', 'changed')]
                tex.append(' & '.join(row) + r'\\')
        tex.append(r'\hline')
    tex.append(r'\end{tabular}')
    return '\n'.join(tex) + '\n'


def verify(write=False):
    spec = importlib.util.spec_from_file_location('cairn_groups', HERE / 'groups.py')
    groups = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(groups)
    groups.verify(table(HERE / 'groups.csv'))
    rows = list(map(integer, table(HERE / 'grants.csv')))
    checked = crosscheck(rows, table(HERE.parent / 'fjord/manifest.csv'),
                         table(HERE.parent / 'suite/direction.csv'))
    result = panel(checked)
    path = HERE / 'panels.tex'
    if write:
        path.write_text(result)
    require(path.read_text() == result, 'training panel differs')
    return checked


if __name__ == '__main__':
    data = verify('--write' in sys.argv)
    for key, r in data.items():
        print(*key, r['work'], r['clocks'], round(r['work'] / r['clocks'], 6))
