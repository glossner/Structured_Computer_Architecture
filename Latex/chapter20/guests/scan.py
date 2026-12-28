"""Collect the 22 complete single-hart Spike-matched programs for each writer."""
import csv
from hashlib import sha256
from pathlib import Path
import re
import sys

from report import CORE, BRANCH, WRITES, FIELDS, LIMIT, require, check, images, validate

COMMON = dict(AHEAD=0, BRANCHES=160, BROOK=0, FOLD=3, GROVE=1, LATE=1,
              LOADS=96, RELAY=0, RESERVE=160, STORES=64, TIDE=0, WEAVE=1, WINDOW=160)


def digest(path):
    with path.open('rb') as src:
        h = sha256()
        for part in iter(lambda: src.read(1 << 20), b''):
            h.update(part)
        return h.hexdigest()


def read(d, name, p, src):
    require((d/'pass.rc').read_text().strip() == '0', 'guest pass')
    require((d/'reference').read_text().strip() == src[name]['reference'], 'reference file')
    sim, *config = (d/'config').read_text().splitlines()
    require(sorted(config) == sorted(f'SUMMIT_{k}={v}' for k, v in
            dict(COMMON, PREFER_ERROR=p).items()), 'matched setup')
    rows = (d/'rtl.log').read_text().splitlines()

    def line(key):
        result, = (t for t in rows if t.startswith(key))
        return result

    def fields(key):
        return {k: int(v) for k, v in re.findall(r'\b(\w+)=(\d+)(?= |$)', line(key))}

    hart = fields('hart=0 cycles=')
    require(line('matched=') == 'matched=' + src[name]['retired'] and hart['traps'] == 0,
            'Spike comparison')
    whole = line('shared mode=terrace check=0 ')
    require('traps=0,0 exit=1 visible=1' in whole and
            f" retired={hart['retired']},0 " in whole and
            fields('shared mode=')['cycles'] == hart['cycles'], 'guest summary')
    require('mshr=3 delay=8/24/90 random=0 prefetch=0' in line('terrace cores='), 'memory')
    require(fields('delivery ')['width'] == 10, 'shared width')
    for key in ['relay h=0 policy=0 ', 'fold h=0 mode=3 ', 'weave h=0 enabled=1 ',
                'tide h=0 enabled=0 ', 'estuary mode=1 ', 'ahead h=0 mode=0 ',
                'brook policy=0 kind=graph ']:
        line(key)
    a, b = fields('grove h=0 policy=1 timed=0 '), fields(f'cairn h=0 prefer={p} ')
    require(a['wrong'] == a['tageWrong'] and a['trained'] == b['edges'], 'writer')
    r = dict(program=name, prefer=p, image=src[name]['image'], reference=src[name]['reference'])
    for group, names in [(hart, CORE), (a, BRANCH), (b, WRITES)]:
        r.update({key: group[key] for key in names})
    for word, label, counter in [('issueTotal','grant','issue'), ('commitTotal','retire','retired')]:
        bins = list(map(int, line(word + ' ').split()[1:]))
        require(len(bins) == 11 and min(bins) >= 0 and sum(bins) == r['cycles'] and
                sum(i*n for i,n in enumerate(bins)) == r[counter], 'width histogram')
        r[label+'Zero'], r[label+'Ten'] = bins[0], bins[10]
        r[label+'EmptySlots'] = 10 * bins[0]
        r[label+'PartialSlots'] = sum((10-i)*bins[i] for i in range(1,10))
    for key, limit in LIMIT.items():
        x = fields(f'basin h=0 resource={key} ')
        require(x['cap'] == limit and x['clocks'] == r['cycles'], 'boundaries')
        r.update({key+'_'+part: x[part] for part in ['sum', 'full', 'peak']})
    check(r, src)
    return sim, r


def build(root, guests):
    src, records, sims = images(), [], set()
    for name in sorted(src):
        for key, path in [('image','code.elf'), ('reference','ref')]:
            require(digest(guests / name / path) == src[name][key], 'guest files')
        for p, mode in enumerate(['First', 'Miss']):
            sim, row = read(root / mode / name, name, p, src)
            sims.add(sim)
            records.append(row)
    require(len(sims) == 1, 'simulator')
    validate(records, src)
    return records


if __name__ == '__main__':
    writer = csv.DictWriter(sys.stdout, fieldnames=FIELDS, lineterminator='\n')
    writer.writeheader()
    writer.writerows(build(*map(Path, sys.argv[1:])))
