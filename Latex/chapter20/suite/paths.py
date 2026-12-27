"""Compare a bounded search interval with the complete program that contains it."""
import csv
from pathlib import Path
import re
import sys

LABELS = {'bfs-256': 'BFS 256', 'bfs-2048': 'BFS 2,048', 'dijkstra': 'Dijkstra'}
HERE = Path(__file__).resolve().parent


def read(file):
    with file.open(newline='') as src:
        return list(csv.DictReader(src))


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def collect(study):
    rows = []
    for key in LABELS:
        d = study / key
        require((d / 'pass.rc').read_text().strip() == '0', key)
        readings = read(d / 'compared.csv')
        a, b = readings
        require(a['core'] == 'reach10' and b['core'] == 'harbor10', key)
        log = (d / 'rtl.log').read_text()
        require(re.findall(r'^matched=(\d+)$', log, re.M) == [b['total']], 'Spike')
        require(' width=10' in log and 'traps=0,0 exit=1 visible=1' in log, 'stop')
        require(f"cycles={b['whole']} retired={b['total']},0 " in log, 'duration')
        for row in readings:
            rows.append(dict(probe=key, **row))
    return rows


def compute(rows):
    table = {(r['probe'], r['core']): r for r in rows}
    require(len(table) == len(rows) == 6, 'each experiment once')
    result = []
    for name, label in LABELS.items():
        old, new = (table[name, core] for core in ('reach10', 'harbor10'))
        for key in ('elf', 'stream', 'reference'):
            require(re.fullmatch('[a-f0-9]{64}', old[key]) and old[key] == new[key], key)
        for key in ('a', 'b', 'total', 'retired'):
            require(old[key] == new[key], key)
        for r in (old, new):
            a, b, total, n, first, last, c, whole = (
                int(r[k]) for k in ('a', 'b', 'total', 'retired',
                                    'first', 'last', 'cycles', 'whole'))
            require(0 < a < b < total and b - a == n, 'instruction bounds')
            require(0 < first <= last <= whole and last - first + 1 == c, 'clock bounds')
            require(round(n / c, 9) == float(r['ipc']), 'IPC')
        result.append((label, n, int(old['cycles']), c, int(old['whole']), whole))
    return result


def verify(write=False):
    rows = read(HERE / 'paths.csv')
    results = compute(rows)
    require(results[0][1:] == (26690, 7944, 7918, 25808, 25696), 'example numbers')
    require(results[1][1:4] == (267162, 68316, 68272), 'second graph')
    require(results[2][1:3] == (1975797, 373050), 'first query')
    parts = [r'\begin{center}\small', r'\begin{tabular}{@{}lrrrrr@{}}\hline',
             r'& & \multicolumn{2}{c}{Region clocks} & \multicolumn{2}{c}{Whole clocks}\\',
             r'Region & Retired & Reach & Harbor & Reach & Harbor\\ \hline']
    for label, *counts in results:
        parts.append(' & '.join([label] + [format(c, ',') for c in counts]) + r'\\')
    text = '\n'.join(parts + [r'\hline\end{tabular}\end{center}', ''])
    out = HERE / 'paths.tex'
    if write:
        out.write_text(text)
    require(out.read_text() == text, 'region table')
    print('Checked three paired intervals, complete stream hashes and clock boundaries.')


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--collect':
        data = collect(Path(sys.argv[2]))
        compute(data)
        with (HERE / 'paths.csv').open('x', newline='') as dest:
            out = csv.DictWriter(dest, list(data[0]), lineterminator='\n')
            out.writeheader()
            out.writerows(data)
        verify(write=True)
    else:
        verify(sys.argv[1:] == ['--write'])
