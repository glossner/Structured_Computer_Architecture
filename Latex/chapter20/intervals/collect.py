"""Collect one-hart guest results from six successful duet.py invocations."""
from hashlib import sha256
from pathlib import Path
import csv
import re
import sys

from report import COUNTS, DECISIONS, KEYS, RTL, SEEDS, WRITERS, control, require, validate


def values(line):
    return {k: int(v) for k, v in re.findall(r'\b(\w+)=(\d+)(?=\s|$)', line)}


def digest(path):
    with path.open('rb') as src:
        return sha256(src.read()).hexdigest()


def receive(folder, images, seed, policy, prior):
    require((folder / 'pass.rc').read_text().strip() == '0', 'duet must pass')
    lines = (folder / 'rtl.log').read_text().splitlines()

    def one(prefix):
        line, = [line for line in lines if line.startswith(prefix)]
        return line

    def bins(prefix):
        hist = list(map(int, one(prefix).split()[1:]))
        require(len(hist) == 11 and min(hist) >= 0, 'ten positions')
        return hist

    source = 'harbor10' if policy == -1 else 'cairn10'
    a = dict(preset=source, source=RTL[source], image=seed,
             gu=digest(images / seed / 'code.elf'), linked=digest(folder / 'both.elf'),
             crc=prior['crc'], prefer=policy)
    require(all(a[k] == prior[k] for k in ['gu', 'linked']), 'guest binaries')
    summary = one('shared mode=terrace check=0 ')
    require('traps=0,0 ' in summary and 'exit=1 visible=1' in summary, 'guest completion')
    require('mshr=3 delay=8/24/90 random=0 prefetch=0' in one('terrace cores='), 'memory')
    require(values(one('delivery '))['width'] == 10, 'delivery')
    for label in ['relay h=0 policy=0 ', 'fold h=0 mode=3 ', 'weave h=0 enabled=1 ',
                  'tide h=0 enabled=0 ', 'estuary mode=1 ', 'ahead h=0 mode=0 ',
                  'brook policy=0 kind=graph ']:
        one(label)
    begin, group = (folder / 'roi.txt').read_text().splitlines()
    timed, aggregate = values(begin), values(group)
    interval = values(one('interval '))
    require(timed['hart'] == interval['hart'] == 0, 'one active hart')
    require(timed['timed'] == aggregate['timed'] == timed['end'] - timed['begin']
            and timed['clocks'] == aggregate['makespan'], 'timed span')
    for k in ['timed', 'first', 'last', 'clocks']:
        require(timed[k] == interval[k], 'second timer')
        a[k] = timed[k]
    a['whole'] = values(summary)['cycles']
    guest = values(one('hart=0 cycles='))
    a['whole_retired'] = guest['retired']
    a.update({k: guest[k] for k in ['issue', 'redirects', 'retries', 'replay']})
    slots = bins('commitTotal ')
    grants = bins('issueTotal ')
    for hist, count in [(slots, a['whole_retired']), (grants, a['issue'])]:
        require(sum(hist) == a['whole'] and sum(i * c for i, c in enumerate(hist)) == count,
                'whole-run histogram')
    a.update(noRetire=slots[0], retireTen=slots[10], issueTen=grants[10],
             zeroSlots=10 * slots[0], partialSlots=sum((10-i) * slots[i] for i in range(1, 10)))
    window = values(one('window h=0 '))
    a.update({k: window[k] for k in ['full', 'lsq', 'peak', 'peakReady']})
    for key, cap in [('live', 160), ('loads', 96), ('stores', 64)]:
        meters = values(one('basin h=0 resource=' + key + ' '))
        require(meters['cap'] == cap and meters['clocks'] == timed['clocks'], 'sampling domain')
        for k in ['sum', 'full']:
            a['roi_' + key + '_' + k] = meters[k]
    for scope in [0, 1]:
        meter = values(one('grove h=0 policy=1 timed=' + str(scope) + ' '))
        require(meter['wrong'] == meter['tageWrong'], 'plain TAGE')
        if scope:
            a.update(timed_branches=meter['branches'], timed_wrong=meter['wrong'])
        else:
            a.update(wholeBranches=meter['branches'], wholeWrong=meter['wrong'],
                     wholeTrained=meter['trained'])
    if policy >= 0:
        meters = values(one('cairn h=0 '))
        require(meters['edges'] == a['wholeTrained'] and meters['prefer'] == policy, 'writer')
        one('fjord h=0 loads=0 stores=0 forwarded=0 replay=0')
        a.update({k: meters[k] for k in DECISIONS})
    return {k: str(a.get(k, '')) for k in KEYS + COUNTS + DECISIONS}


def collect(root, images, prior):
    rows = [receive(root / WRITERS[p] / key, images, key, p, prior[key])
            for key in SEEDS for p in WRITERS]
    validate(rows, prior)
    return rows


if __name__ == '__main__':
    runs, guests = map(Path, sys.argv[1:])
    data = collect(runs, guests, control())
    writer = csv.DictWriter(sys.stdout, fieldnames=list(data[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(data)
