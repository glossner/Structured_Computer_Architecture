"""Read the isolated Cairn10 maps, reconcile path budgets and typeset the table."""
import csv
from decimal import Decimal
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BLOCKS = {
    'product': ('RapidsProduct', 'Integer product'),
    'quotient': ('RapidsDivide', 'Integer quotient'),
    'half': ('ArithmeticPipe_2', 'Arithmetic H'),
    'single': ('ArithmeticPipe', 'Arithmetic S'),
    'double': ('ArithmeticPipe_1', 'Arithmetic D'),
    'halfroot': ('FractionPipe_4', 'Divide or root H'),
    'singleroot': ('FractionPipe', 'Divide or root S'),
    'doubleroot': ('FractionPipe_2', 'Divide or root D'),
    'long': ('InletRoots', 'Shared long paths'),
    'short': ('InletShort', 'Short operations'),
    'route': ('Horizon', 'Route lookup'),
    'intake': ('SharedDecode', 'Shared decode'),
}
LABELS = ('name top cells flops um2 electrical hold_ps launch capture levels max_fanout '
          'buffers buffer_ps worst_cell worst_ps worst_fanout cq_ps logic_ps setup_ps '
          'r2r_ps inputs_ps outputs_ps through_ps overall_ps overall_from overall_to').split()
BOUNDARIES = ('r2r_ps', 'inputs_ps', 'outputs_ps', 'through_ps')


def require(condition, item):
    if not condition:
        raise ValueError(item)


def load(path):
    with path.open() as f:
        reader = csv.DictReader(f)
        require(reader.fieldnames == LABELS, 'header')
        return list(reader)


def verify_rows(rows):
    data = {r['name']: r for r in rows}
    require(len(data) == len(rows) and data.keys() == BLOCKS.keys(), 'module set')
    for name, r in data.items():
        require(set(r) == set(LABELS) and r['top'] == BLOCKS[name][0], 'elaboration')
        require(all(r[x] for x in LABELS if x != 'through_ps'), 'missing value')
        require(int(r['cells']) > int(r['flops']) > 0 and Decimal(r['um2']) > 0, 'inventory')
        require(int(r['electrical']) == 0 and Decimal(r['hold_ps']) > 0, 'electrical or hold')
        require(0 <= int(r['buffers']) <= int(r['levels']) and
                int(r['max_fanout']) >= int(r['worst_fanout']) > 0, 'path length or fanout')
        require(0 <= Decimal(r['buffer_ps']) <= Decimal(r['logic_ps']) and
                0 < Decimal(r['worst_ps']) <= Decimal(r['logic_ps']), 'component delay')
        total = sum(Decimal(r[k]) for k in ('cq_ps', 'logic_ps', 'setup_ps'))
        required = Decimal(r['r2r_ps'])
        require(abs(total - required) < Decimal('0.01'), 'register budget')
        paths = [Decimal(r[k]) for k in BOUNDARIES if r[k]]
        require(min(paths) > 0 and max(paths) == Decimal(r['overall_ps']), 'boundary')
        if max(paths) == required:
            require((r['launch'], r['capture']) == (r['overall_from'], r['overall_to']),
                    'limiting registers')
    return data


def panel(d):
    lines = [r'\begin{tabular}{@{}lrrrrr@{}}\hline',
             r'Block & Registers & Area & Depth & R2R & All paths\\\hline']
    for key, (_, label) in BLOCKS.items():
        r = d[key]
        cells = [label, f"{int(r['flops']):,}", f"{Decimal(r['um2']):,.2f}", r['levels']]
        cells += [f'{Decimal(r[k]):,.2f}' for k in ['r2r_ps', 'overall_ps']]
        lines.append(' & '.join(cells) + r'\\')
        if key in ('quotient', 'doubleroot', 'short'):
            lines.append(r'\hline')
    return '\n'.join(lines + [r'\hline\end{tabular}', ''])


def verify(write=False):
    rows = verify_rows(load(HERE / 'modules.csv'))
    rendered = panel(rows)
    p = HERE / 'paths.tex'
    if write:
        p.write_text(rendered)
    require(p.read_text() == rendered, 'stale delay table')
    return rows


if __name__ == '__main__':
    print(len(verify('--write' in sys.argv)), 'isolated maps checked')
