"""Derive the scalar FP transfer tables from checked retirement receipts."""
import hashlib
from pathlib import Path
import sys

if __package__:
    from .collect import CASES, KERNELS, load, require
else:
    from collect import CASES, KERNELS, load, require

HERE = Path(__file__).resolve().parent
FILES = ('manifest', 'transfers', 'harbor', 'fjord', 'whole', 'kernels')
MODES = ('direct', 'cached', 'delayed')


def budget(rows):
    loads, stores = {}, {}
    for r in rows:
        name = r['program']
        require(name not in loads, 'duplicate image')
        loads[name] = sum(int(r[x]) for x in ['c.fld', 'flh', 'flw', 'fld'])
        stores[name] = sum(int(r[x]) for x in ['c.fsd', 'fsh', 'fsw', 'fsd'])
    require(len(loads) == 22 and sum(int(r['retired']) for r in rows) == 54836398,
            'input collection')
    require(set(k for k in loads if loads[k] + stores[k]) == set(CASES[:-2]),
            'active images')
    require(sum(loads.values()) + sum(stores.values()) == 175007, 'transfers')
    return {k: (loads[k], stores[k]) for k in loads}


def ports(rows, candidate):
    table = {}
    for r in rows:
        h, mode = int(r['harts']), r['memory']
        key = h, mode
        require(r['case'] == 'fpstream' and key not in table, 'probe')
        vals = {k: int(v) for k, v in r.items() if k not in ('case', 'memory')}
        require(vals['payload'] == 625 and vals['retired'] >= 625 * h, key)
        require(vals['issue0'] + vals['issue1'] == vals['grants'], 'shared grants')
        require(0 <= vals['longest42'] <= vals['both42'] <= vals['offer42'] <= vals['cycles'],
                'transfers vs offers')
        require(vals['both42'] <= min(vals['read4'], vals['write2']), 'simultaneous')
        if candidate:
            if mode == 'direct':
                require(vals['longest42'] >= 2, 'consecutive grants')
        else:
            require(vals['both42'] == 0, 'unexpected baseline burst')
        table[key] = vals
    require(set(table) == {(h, m) for h in (1, 2) for m in MODES}, 'port coverage')
    return table


def align(rows, name, order, fields):
    table = {}
    for r in rows:
        key, core = r[name], r['core']
        require((core, key) not in table, 'duplicate')
        table[core, key] = r
    require(set(table) == {(c, n) for c in ('harbor', 'fjord') for n in order}, name)
    for k in order:
        a, b = table['harbor', k], table['fjord', k]
        require(all(a[f] == b[f] for f in fields), 'unlike work')
        for r in (a, b):
            idle = int(r['retire0'])
            require(sum(int(r[f]) for f in ('inactive', 'waiting', 'done', 'load', 'store'))
                    <= idle <= int(r['cycles']), 'idle clocks')
            require(int(r['issue0']) + int(r['issue10']) <= int(r['cycles']), 'issue clocks')
            require(int(r['retire10']) + idle <= int(r['cycles']), 'retirement clocks')
        yield k, a, b


def programs(rows, expect):
    totals = []
    for k, a, b in align(rows, 'program', CASES, ('image', 'reference', 'retired')):
        ld, st = expect[k]
        # The event counts describe the main window only. A transfer can
        # execute in the serial fallback, so demand is an upper bound.
        require(0 <= int(b['wide_loads']) <= ld and 0 <= int(b['wide_stores']) <= st,
                'load/store accounting')
        if ld + st:
            require(int(b['wide_loads']) + int(b['wide_stores']) > 0, 'missing activity')
        else:
            require(a['cycles'] == b['cycles'] and a['issues'] == b['issues'], 'integer control')
        totals.append((k, int(a['retired']), int(a['cycles']), int(b['cycles'])))
    return totals


def kernels(rows):
    same = ('elf', 'inputs', 'output', 'all_instructions', 'first_index', 'end_index',
            'kernel_instructions', 'events', 'roi_load', 'roi_store')
    totals = []
    for k, a, b in align(rows, 'kernel', KERNELS, same):
        for r in (a, b):
            n, c = int(r['kernel_instructions']), int(r['kernel_cycles'])
            require(0 < n == int(r['end_index']) - int(r['first_index']) <
                    int(r['all_instructions']), 'ROI instructions')
            require(0 < c == int(r['last']) - int(r['first']) + 1 <=
                    int(r['whole_cycles']) == int(r['cycles']), 'ROI clocks')
            require(sum(int(r['gap_' + field]) for field in ('load', 'store', 'other')) == c,
                    'inter-retirement intervals')
            require(round(n / c, 9) == float(r['kernel_ipc']), 'ROI IPC')
        if k == 'SOR':
            require(tuple(map(int, (a['roi_load'], a['roi_store']))) == (5523, 1800), 'SOR')
            require((b['wide_loads'], b['wide_stores']) == (b['roi_load'], b['roi_store']),
                    'SOR window versus interval')
            require(tuple(int(b[x]) for x in ('all_instructions', 'first_index', 'end_index')) ==
                    (85587, 271, 28212), 'SOR guest boundaries')
        else:
            require(a['kernel_cycles'] == b['kernel_cycles'] and a['cycles'] == b['cycles'],
                    'integer controls')
        totals.append((k, int(a['kernel_instructions']), int(a['kernel_cycles']),
                       int(b['kernel_cycles'])))
    return totals


def panel(data, title):
    text = [r'\begin{center}\small', r'\begin{tabular}{@{}lrrrrr@{}}\hline',
            title + r' & Retired & Harbor & Fjord & IPC H & IPC F\\ \hline']
    for name, retired, a, b in data:
        text.append(f'{name} & {retired:,} & {a:,} & {b:,} & {retired/a:.3f} & {retired/b:.3f}'
                    + r'\\')
    return '\n'.join(text + [r'\hline\end{tabular}\end{center}', ''])


def panels(data):
    need = budget(data['transfers'])
    manifest = {r['program']:r for r in data['manifest']}
    require(len(manifest) == 22 and set(manifest) == set(need), 'manifest coverage')
    for r in data['whole']:
        require(all(r[k] == manifest[r['program']][k] for k in ('image','reference','retired')),
                'image, stopping point or reference changed')
    a, b = ports(data['harbor'], False), ports(data['fjord'], True)
    probe = [r'\begin{center}\small', r'\begin{tabular}{@{}rlrrrrr@{}}\hline',
             r'Harts & Path & Harbor & Fjord & Offers & Accepted & Streak\\ \hline']
    for key in sorted(a, key=lambda x: (x[0], MODES.index(x[1]))):
        h, m = key
        old, new = a[key], b[key]
        probe.append(f"{h} & {m} & {old['cycles']:,} & {new['cycles']:,} & "
                     f"{new['offer42']:,} & {new['both42']:,} & {new['longest42']:,}" + r'\\')
    return {'bursts': '\n'.join(probe + [r'\hline\end{tabular}\end{center}', '']),
            'regions': panel(kernels(data['kernels']), 'Kernel'),
            'images': panel(programs(data['whole'], need), 'Image')}


def receipts(folder=HERE):
    files = [(folder / (f + '.csv')) for f in FILES]
    lines = [hashlib.sha256(p.read_bytes()).hexdigest() + ',' + p.name for p in files]
    require(lines == (folder / 'digests.csv').read_text().splitlines(), 'receipt changed')
    return {k: load(p) for k, p in zip(FILES, files)}


def verify(write=False):
    for name, text in panels(receipts()).items():
        path = HERE / (name + '.tex')
        if write:
            path.write_text(text)
        require(path.read_text() == text, name)
    print('Checked 22 scans, 12 port probes, 10 kernel intervals and 14 complete images.')


if __name__ == '__main__':
    verify(sys.argv[1:] == ['--write'])
