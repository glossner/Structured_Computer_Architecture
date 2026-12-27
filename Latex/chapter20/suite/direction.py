"""Validate one complete shortest-path query under three selectable direction policies."""
import csv
from pathlib import Path
import re
import sys

if __package__:
    from .paths import read, require
else:
    from paths import read, require

HERE = Path(__file__).resolve().parent
ORDER = ('localWrong', 'tageWrong', 'scWrong')
LABELS = ('Local', 'TAGE', 'TAGE-SC')


def counters(src, result, core, mode):
    log = src.read_text()
    require(re.findall(r'^matched=(\d+)$', log, re.M) == [result['total']], src)
    shared, = re.findall(r'^shared (.*)$', log, re.M)
    require(f"cycles={result['whole']} retired={result['total']},0 " in shared, src)
    require('traps=0,0 exit=1 visible=1' in shared, src)
    text, = re.findall(r'^grove h=0 (.*)$', log, re.M)
    counts = dict(x.split('=') for x in text.split())
    require(int(counts['policy']) == mode and int(counts['timed']) == 0, src)
    require(result['core'] == core, src)
    return dict(**result, **counts)


def collect(harbor, reach):
    rows = []
    first = harbor / 'dijkstra'
    old, new = read(first / 'compared.csv')
    rows.append(counters(reach, old, 'reach10', 1))
    reference = (first / 'config').read_text()
    require(reference.count('SUMMIT_GROVE=1\n') == 1, 'original policy')
    for mode in (0, 1, 2):
        src = first if mode == 1 else harbor / f'dijkstra-{mode}'
        require((src / 'pass.rc').read_text().strip() == '0', src)
        target = reference.replace('SUMMIT_GROVE=1\n', f'SUMMIT_GROVE={mode}\n')
        require((src / 'config').read_text() == target, 'more than one setting changed')
        control, record = read(src / 'compared.csv')
        require(old == control, 'control changed')
        rows.append(counters(src / 'rtl.log', record, 'harbor10', mode))
    return rows


def evaluate(rows):
    require(len(rows) == 4, 'policy count')
    for k in ('elf','reference','stream','total','retired','a','b','branches','taken'):
        require(len({r[k] for r in rows}) == 1, k)
    require(tuple(int(rows[0][k]) for k in ('total','retired','branches','taken'))
            == (2097669,1975797,494719,201392), 'guest')
    entries = []
    for expected, r in zip([('reach10',1),('harbor10',0),('harbor10',1),('harbor10',2)], rows):
        core, mode = expected
        require(r['core'] == core and int(r['policy']) == mode, 'setting')
        n,c,b,w,alt,trained = (int(r[k]) for k in ('retired','cycles','branches','wrong',
                                                     'alternate','trained'))
        require(int(r['last']) - int(r['first']) + 1 == c <= int(r['whole']), 'clock interval')
        require(int(r['b'])-int(r['a']) == n and round(n / c, 9)==float(r['ipc']), 'ROI')
        require(0 <= w == int(r[ORDER[mode]]) <= b, 'active decisions')
        require(0 <= alt <= int(r['provider']) <= b and 0 < trained <= b, 'provider')
        require(int(r['scWrong']) == int(r['tageWrong']) - int(r['fixed']) + int(r['harmed']),
                'corrector events')
        entries.append(('Reach' if core == 'reach10' else 'Harbor', LABELS[mode],
                        w, alt, trained, c, n / c))
    return entries


def verify(write=False):
    data = read(HERE / 'direction.csv')
    primary = [r for r in read(HERE / 'paths.csv') if r['probe'] == 'dijkstra']
    for a, b in zip(primary, (data[0], data[2])):
        require(all(a[k] == b[k] for k in a if k != 'probe'), 'mismatched Dijkstra case')
    parts = [r'\begin{center}\small', r'\begin{tabular}{@{}llrrrrr@{}}\hline',
             r'& & \multicolumn{3}{c}{Whole guest} & \multicolumn{2}{c}{First query}\\',
             r'Core & Policy & Wrong & Alternate & Trained & Clocks & IPC\\ \hline']
    for core, policy, w, alt, train, c, ipc in evaluate(data):
        parts.append(f'{core} & {policy} & {w:,} & {alt:,} & {train:,} & {c:,} & {ipc:.3f}'
                     + r'\\')
    text = '\n'.join(parts + [r'\hline\end{tabular}\end{center}', ''])
    out = HERE / 'direction.tex'
    if write:
        out.write_text(text)
    require(text == out.read_text(), 'direction panel')
    print('Checked one query with identical input and retired stream under three Harbor policies.')


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--collect':
        rows = collect(Path(sys.argv[2]), Path(sys.argv[3]))
        evaluate(rows)
        with (HERE / 'direction.csv').open('x', newline='') as f:
            out = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
            out.writeheader()
            out.writerows(rows)
        verify(True)
    else:
        verify(sys.argv[1:] == ['--write'])
