"""Extract counters and complete architectural stream hashes from the lab."""
import csv
from hashlib import sha256
from pathlib import Path
import sys


NAMES = ('stride128', 'gather512', 'masked')
MODES = ('plain', 'stride', 'indexed', 'combined')
KINDS = ('stride', 'graph')
FIELDS = ('offers busy hit allocated useful late store evicted resident pending '
          'displaced dirty').split()


def save(path, rows):
    with path.open('w', newline='') as f:
        output = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        output.writeheader()
        output.writerows(rows)


def load(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def collect(directed, graphs, out):
    out.mkdir(exist_ok=True, parents=True)
    probes = []
    for name in NAMES:
        for index, mode in enumerate(MODES):
            path = directed / 'tests' / f'brook_{name}-brook-{index}'
            lines = path.with_suffix('.log').read_text().splitlines()

            def record(prefix):
                line, = (s for s in lines if s.startswith(prefix))
                return dict(t.split('=', 1) for t in line.split() if '=' in t)

            stats = record('hart=0 ')
            digest = sha256()
            count = last = 0
            with path.with_suffix('.trace').open('rb') as stream:
                for line in stream:
                    cycle, event = line.split(b' ', 1)
                    if not last <= int(cycle) <= int(stats['cycles']):
                        raise ValueError(path)
                    digest.update(event)
                    count += 1
                    last = int(cycle)
            if count != int(stats['retired']) or int(stats['traps']) != 0:
                raise ValueError(path)
            row = dict(probe=name, mode=mode, retired=count, cycles=stats['cycles'],
                       events=digest.hexdigest(), guard=record('brook h=0 ')['guard'])
            for k in KINDS:
                counts = record(f'brook policy={index} kind={k} ')
                row.update({k+'_'+f: counts[f] for f in FIELDS})
            probes.append(row)
    save(out / 'probes.csv', probes)
    save(out / 'graph.csv', [row for n in (256, 2048)
                             for row in load(graphs / f'bfs-{n}' / 'results.csv')])
    guards = []
    for line in (directed / 'guard.log').read_text().splitlines():
        case, retired, returned, trained, offers, blocked = line.split()
        guards.append(dict(case=case, retired=retired, returned=returned,
                           trained=trained, offers=offers, blocked=blocked))
    save(out / 'guards.csv', guards)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit('collect.py DIRECTED GRAPHS OUT')
    collect(*map(Path, sys.argv[1:]))
