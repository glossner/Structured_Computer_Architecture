"""Reconcile the two product launch budgets on timed RV64 CoreMark."""
from pathlib import Path
from hashlib import sha256
from math import isclose
import csv

HERE = Path(__file__).resolve().parent
PRESETS = ('rapids10', 'rapids10x4')
IMAGES = ('gzu', 'gzu-validation')
CHECKS = ('e9f5/e714/1fd7/8e3a/988c', '18f2/e3c1/0747/8d84/844d')


def read(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check(rows, reference):
    lookup = {(r['image'], r['preset']): r for r in rows}
    require(len(rows) == len(lookup) == 4 and
            set(lookup) == {(i, p) for i in IMAGES for p in PRESETS}, 'coverage')
    for image, crc in zip(IMAGES, CHECKS):
        old, = [r for r in reference if r['case'] == image]
        for preset in PRESETS:
            r = lookup[image, preset]
            require(r['gu'] == old['source'] and r['linked'] == old['image'] and
                    r['crc'] == crc and r['source'] == '7393be94e44f54e9a75833ea8c39a56012ffc076',
                    'binary, checksum or revision')
            require(r['active'] == '1' and r['hart'] == '0', 'one hart')
            n, c = int(r['timed']), int(r['clocks'])
            require(n == int(old['timed']) == int(old['end']) - int(old['begin']), 'timed work')
            require(c == int(r['last']) - int(r['first']) + 1 and c > 0, 'inclusive span')
            require(isclose(n / c, float(r['ipc']), rel_tol=0, abs_tol=5e-10), 'IPC')
            require(int(r['timed_branches']) == int(old['branch_branches']) and
                    0 <= int(r['timed_wrong']) <= int(r['timed_branches']), 'directions')
            require(int(r['whole_retired']) > n and int(r['whole']) > c, 'whole guest')
        a, b = (lookup[image, p] for p in PRESETS)
        require(a['whole_retired'] == b['whole_retired'], 'whole work')
    return lookup


def panel(lookup):
    text = [r'\begin{tabular}{@{}lrrrrr@{}}\hline',
            r'Seed & Starts & Retired & Clocks & IPC & Direction errors\\ \hline']
    for image, seed in zip(IMAGES, ('P', 'V')):
        for preset, starts in zip(PRESETS, (2, 4)):
            r = lookup[image, preset]
            values = [seed, str(starts)] + [f'{int(r[k]):,}' for k in ('timed', 'clocks')]
            values += [f"{int(r['timed']) / int(r['clocks']):.5f}", f"{int(r['timed_wrong']):,}"]
            text.append(' & '.join(values) + r'\\')
    text.append(r'\hline\end{tabular}')
    return '\n'.join(text) + '\n'


def verify(write=False):
    src = HERE / 'products.csv'
    data = check(read(src), read(HERE.parent / 'tide/timed.csv'))
    require(sha256(src.read_bytes()).hexdigest() == '56564b32b35d6930292aedb7a07fcbc6c6f683eaaa7d4da4aac7b2f07fad0be8', 'dated results')
    figure = panel(data)
    f = HERE / 'products.tex'
    if write:
        f.write_text(figure)
    require(f.read_text() == figure, 'stale table')
    changes = [tuple(int(data[i, PRESETS[1]][k]) - int(data[i, PRESETS[0]][k])
                     for k in ('clocks', 'timed_wrong')) for i in IMAGES]
    require(changes == [(841, 5843), (8355, 2784)], 'worked answers')


if __name__ == '__main__':
    verify()
