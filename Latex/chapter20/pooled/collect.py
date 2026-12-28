"""Read completed two-hart GU100 guests from duet.py."""
import csv
from hashlib import sha256
from pathlib import Path
import re
import sys

from report import (SEEDS, WRITERS, CONTROLS, HART, DECISIONS, GROUP, require,
                    validate, cohorts, solo)


def fields(line):
    return {k: int(v) for k, v in re.findall(r'\b(\w+)=(\d+)(?=\s|$)', line)}


def read(folder, images, old):
    require((folder / 'pass.rc').read_text().strip() == '0', 'duet must pass')
    seed, p = old['image'], old['prefer']
    common = {k: old[k] for k in CONTROLS}
    common['linked'] = sha256((folder / 'both.elf').read_bytes()).hexdigest()
    require(common['gu'] == sha256((images / seed / 'code.elf').read_bytes()).hexdigest(),
            'GU source binary')
    rows = (folder / 'rtl.log').read_text().splitlines()
    hart0, hart1, total = (folder / 'roi.txt').read_text().splitlines()

    def one(start):
        hit, = [line for line in rows if line.startswith(start)]
        return hit

    shared = one('shared mode=terrace check=0 ')
    require('traps=0,0 ' in shared and 'exit=1 visible=1' in shared, 'guest checks')
    require('mshr=3 delay=8/24/90 random=0 prefetch=0' in one('terrace cores='), 'memory')
    one('estuary mode=1 ')
    one('brook policy=0 kind=graph ')
    require(fields(one('delivery '))['width'] == 10, 'decode width')
    measured = fields(total)
    clocks = fields(shared)
    group = dict(common, work=measured['timed'], makespan=measured['makespan'],
                 whole=clocks['cycles'], mixed=clocks['mixed'], issueTen=clocks['all10'])
    harts = []
    for hart, record in enumerate([hart0, hart1]):
        scope = fields(record)
        require(scope['hart'] == hart and scope['timed'] == scope['end'] - scope['begin'],
                'reference interval')
        mark, = [fields(line) for line in rows if line.startswith('interval ')
                 and fields(line)['hart'] == hart]
        keys = ('timed', 'first', 'last', 'clocks')
        require(all(scope[k] == mark[k] for k in keys), 'second timer')
        identity = f'h={hart} '
        for stem, setting in [('relay', 'policy=0'), ('fold', 'mode=3'), ('weave', 'enabled=1'),
                              ('tide', 'enabled=0'), ('ahead', 'mode=0')]:
            one(f'{stem} {identity}{setting} ')
        for key, cap in [('live', 160), ('unfinished', 160), ('controls', 160),
                         ('loads', 96), ('stores', 64)]:
            m = fields(one(f'basin {identity}resource={key} '))
            require(m['cap'] == cap and m['clocks'] == scope['clocks'], 'window scope')
        h = fields(one(f'hart={hart} cycles='))
        a = fields(one(f'grove {identity}policy=1 timed=1 '))
        b = fields(one(f'grove {identity}policy=1 timed=0 '))
        require(a['wrong'] == a['tageWrong'], 'predictor')
        r = dict(common, hart=hart, timed_branches=a['branches'], timed_wrong=a['wrong'],
                 wholeBranches=b['branches'], wholeWrong=b['wrong'], wholeTrained=b['trained'],
                 whole_retired=h['retired'])
        r.update({k: scope[k] for k in keys})
        r.update({k: h[k] for k in ('issue', 'redirects', 'replay', 'retries')})
        if p >= 0:
            meter = fields(one(f'cairn {identity}prefer={p} '))
            require(meter['edges'] == r['wholeTrained'], 'trainer grants')
            r.update({k: meter[k] for k in DECISIONS})
            one(f'fjord {identity}loads=0 stores=0 forwarded=0 replay=0')
        harts.append({k: r.get(k, '') for k in CONTROLS + HART + DECISIONS})

    for name, field in [('issueTotal', 'issue'), ('commitTotal', 'whole_retired')]:
        bins = list(map(int, one(name + ' ').split()[1:]))
        require(min(bins) >= 0 and len(bins) == 11 and sum(bins) == group['whole'],
                'shared histogram')
        require(sum(i * n for i, n in enumerate(bins)) == sum(h[field] for h in harts),
                'weighted histogram')
        if field == 'whole_retired':
            group.update(noRetire=bins[0], retireTen=bins[-1], zeroSlots=10*bins[0],
                         partialSlots=sum((10-i)*bins[i] for i in range(1, 10)))
        else:
            require(group['issueTen'] == bins[-1], 'full starts')
    return {k: group[k] for k in CONTROLS + GROUP}, harts


def build(root, images):
    one = solo()
    groups, records = [], []
    for image in SEEDS:
        for p, mode in WRITERS.items():
            g, rows = read(root / mode / image, images, one[image, p])
            groups.append(g)
            records.extend(rows)
    validate(records, groups, one, cohorts())
    return {'harts': records, 'pairs': groups}


if __name__ == '__main__':
    runs, images, target = map(Path, sys.argv[1:])
    data = build(runs, images)
    target.mkdir()
    for key, rows in data.items():
        with (target / (key + '.csv')).open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
