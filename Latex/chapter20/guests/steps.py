"""Single-hart cold cached GU100 only. Check original guest identity before grouping."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from intervals.report import SEEDS, require, table, verify as solo


def original(folder, file='groups', **fields):
    data = table(HERE.parent / folder / (file + '.csv'))
    return [r for r in data if all(r[k] == str(v) for k, v in fields.items())]


def history():
    ref = solo()
    groups = {}
    for label, entries in [
        ('Confluence', original('confluence', mode='cached', harts=1)),
        ('Relay8 value', original('relay', policy=1, harts=1)),
        ('Relay8 memory', original('relay', policy=2, harts=1)),
        ('Relay8 both', original('relay', policy=3, harts=1)),
        ('Fold8 both', original('fold', mask=3, policy=0)),
        ('Grove8 TAGE', original('grove', grove=1, mask=0, policy=0)),
        ('Grove8 TAGE-SC', original('grove', grove=2, mask=0, policy=0)),
        ('Grove8 TAGE plus', original('grove', grove=1, mask=3, policy=2)),
        ('Reach8', original('reach', width=8)),
        ('Reach10', original('reach', width=10)),
        ('Weave10', original('weave', 'timed')),
        ('Tide10', original('tide', 'timed'))
    ]:
        require(len(entries) == 2 and {x['case'] for x in entries} == set(SEEDS), 'two seeds')
        clocks = {}
        for row in entries:
            seed = row['case']
            prior = ref[seed, 0]
            require(row['source'] == prior['gu'] and row['image'] == prior['linked'] and
                    int(row['timed']) == prior['timed'], 'same guest')
            clocks[seed] = int(row['clocks'] if 'clocks' in row else row['makespan'])
        groups[label] = clocks
    for name in ['Rapids10', 'Rapids10x4']:
        rows = original('suite', 'products', preset=name.lower(), active=1)
        require(len(rows) == 2 and {r['image'] for r in rows} == set(SEEDS), 'two products')
        groups[name] = {}
        for row in rows:
            seed = row['image']
            require(all(str(ref[seed, 0][k]) == row[k] for k in ('gu','linked','timed','crc')),
                    'same product input')
            groups[name][seed] = int(row['clocks'])
    for p, title in [(-1,'Harbor10'), (0,'Cairn10 First'), (1,'Cairn10 Miss')]:
        groups[title] = {seed: ref[seed, p]['clocks'] for seed in SEEDS}
    return groups


def verify(write=False):
    ref, groups = solo(), history()
    lines = [r'\begin{tabular}{@{}lrrrr@{}}\hline',
             r'One active hart & P clocks & P IPC & V clocks & V IPC\\\hline']
    for label, pair in groups.items():
        if label in ('Reach8','Rapids10'):
            lines.append(r'\hline')
        cells = [label]
        for seed in SEEDS:
            n, c = ref[seed, 0]['timed'], pair[seed]
            cells.extend([f'{c:,}', f'{n / c:.4f}'])
        lines.append(' & '.join(cells) + r'\\')
    text = '\n'.join(lines + [r'\hline\end{tabular}', ''])
    panel = HERE / 'steps.tex'
    if write:
        panel.write_text(text)
    require(panel.read_text() == text, 'stale cumulative table')
    return groups


if __name__ == '__main__':
    verify('--write' in sys.argv)
