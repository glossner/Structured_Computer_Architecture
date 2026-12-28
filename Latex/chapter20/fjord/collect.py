"""Read logs and compare full-image references. No benchmark payloads required."""
import csv
import hashlib
from pathlib import Path
import re
import sys


POLICY = dict(AHEAD=0, BRANCHES=160, BROOK=0, FOLD=3, GROVE=1, LATE=1,
              LOADS=96, RELAY=0, RESERVE=160, STORES=64, TIDE=0, WEAVE=1, WINDOW=160)
CASES = ('st', 'nbody', 'minver', 'wikisort', 'cubic', 'fir', 'coremark')
KERNELS = ('WEBP', 'FIXED', 'LPC', 'SOR', 'LZ4')


def require(test, msg):
    if not test:
        raise ValueError(msg)


def load(file):
    with file.open(newline='') as stream:
        return list(csv.DictReader(stream))


def named(file, key):
    data = load(file)
    table = {r[key]: r for r in data}
    require(len(table) == len(data), 'duplicate row')
    return table


def write(folder, file, rows):
    with (folder / file).open('x', newline='') as stream:
        out = csv.DictWriter(stream, list(rows[0]), lineterminator='\n')
        out.writeheader()
        out.writerows(rows)


def read_log(d, core, count):
    image, *pairs = (d / 'config').read_text().splitlines()
    require(Path(image).parts[-3:] == (core + '10', 'terrace-metered', 'VConfluence'), image)
    expected = sorted(f'SUMMIT_{k}={v}' for k, v in POLICY.items())
    require(sorted(pairs) == expected, d)
    text = (d / 'rtl.log').read_text()
    require(text.count('mode=terrace check=0') == 1 and 'exit=1 visible=1' in text, d)
    require('mshr=3 delay=8/24/90 random=0 prefetch=0' in text, d)
    require(re.findall(r'^matched=(\d+)$', text, re.M) == [str(count)], d)
    shared, = re.findall(r'^shared (.*)$', text, re.M)
    fields = dict(p.split('=') for p in shared.split())
    clocks, issues = int(fields['cycles']), int(fields['issue'].split(',')[0])
    require(fields['retired'] == f'{count},0' and fields['traps'] == '0,0', d)

    def hist(tag, size):
        matches, = re.findall('^' + tag + ' (.*)$', text, re.M)
        vals = list(map(int, matches.split()))
        require(len(vals) == size and min(vals) >= 0, tag)
        return vals

    retire, issue, idle = hist('retire0', 11), hist('issue0', 11), hist('noCommit0', 9)
    for sample, total in [(retire, count), (issue, issues)]:
        require(sum(sample) == clocks, 'clock total')
        require(sum(i * x for i, x in enumerate(sample)) == total, 'slot total')
    require(sum(idle) == retire[0], 'idle partition')
    moves = re.findall(r'^fjord h=0 loads=(\d+) stores=(\d+) forwarded=(\d+) replay=(\d+)$',
                       text, re.M)
    require(len(moves) == int(core == 'fjord'), core)
    result = dict(cycles=clocks, issues=issues, retire0=retire[0], retire10=retire[10],
                  issue0=issue[0], issue10=issue[10], inactive=idle[0], waiting=idle[3],
                  done=idle[4], load=idle[5], store=idle[6])
    keys = ('wide_loads', 'wide_stores', 'forwarded', 'replays')
    result.update(dict(zip(keys, moves[0] if moves else ['-'] * 4)))
    return result


def transfer(encoded):
    # RV64C doubleword FP memory operations and uncompressed FL*/FS*.
    if (encoded & 3) in (0, 2):
        return {1: 'load', 5: 'store'}.get(encoded >> 13, 'other')
    if (encoded & 3) == 3 and ((encoded >> 12) & 7) in (1, 2, 3):
        return {7: 'load', 39: 'store'}.get(encoded & 127, 'other')
    return 'other'


def interval(path, row):
    lo, hi = int(row['first_index']), int(row['end_index'])
    require(0 < lo < hi < int(row['all_instructions']), path)
    totals = dict(load=0, store=0, other=0)
    gaps = dict.fromkeys(totals, 0)
    last = -1
    prior = None
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for j, raw in enumerate(source):
            stamp, event = raw.split(b' ', 1)
            tick = int(stamp)
            require(tick >= last, 'time reversal')
            digest.update(event)
            if lo <= j < hi:
                kind = transfer(int(event.split()[3], 16))
                totals[kind] += 1
                if prior is None:
                    require(tick == int(row['first']), 'entry')
                else:
                    gaps[prior] += tick - last
                prior = kind
            if j + 1 == hi:
                gaps[prior] += 1
                require(tick == int(row['last']), 'last included retirement')
            last = tick
    require(j + 1 == int(row['all_instructions']), 'trace length')
    require(sum(totals.values()) == int(row['kernel_instructions']) == hi - lo, 'region count')
    require(sum(gaps.values()) == int(row['kernel_cycles']), 'region clocks')
    require(digest.hexdigest() == row['events'], 'retirement digest')
    return dict(roi_load=totals['load'], roi_store=totals['store'],
                gap_load=gaps['load'], gap_store=gaps['store'], gap_other=gaps['other'])


def collect(root, out):
    lab = root / 'fjord'
    ref = named(root / 'bypass/runs/broad/all.csv', 'program')
    samples = []
    kernels = []
    for core in ('harbor', 'fjord'):
        places = root / core
        for program in CASES:
            data = ref[program]
            n = int(data['retired'])
            d = lab / 'runs' / ('selected-' + core) / program
            if program in ('coremark', 'fir') and core == 'harbor':
                d = places / 'runs/broad' / program
            require((d / 'pass.rc').read_text().strip() == '0', d)
            require((d / 'reference').read_text().strip() == data['reference'], d)
            samples.append(dict(program=program, core=core, image=data['image'],
                                reference=data['reference'], retired=n, **read_log(d, core, n)))
        ports = named(places / 'checks/ports.csv', 'kernel')
        for key in KERNELS:
            row = ports[key]
            d = places / 'runs/pts' / key
            require(load(d / 'measured.csv') == [row], key)
            diag = read_log(d, core, int(row['all_instructions']))
            require(str(diag['cycles']) == row['whole_cycles'], d)
            kernels.append(dict(core=core, **row, **interval(d / 'retire', row), **diag))
        moves = lab / 'runs' / (core + '-ports') / 'totals.csv'
        write(out, core + '.csv', load(moves))
    census = load(lab / 'checks/demand.csv')
    fields = ('program','image','reference','retired')
    manifest = [{col:ref[x['program']][col] for col in fields} for x in census]
    write(out, 'manifest.csv', manifest)
    write(out, 'transfers.csv', census)
    write(out, 'whole.csv', samples)
    write(out, 'kernels.csv', kernels)


if __name__ == '__main__':
    collect(Path(sys.argv[1]), Path(sys.argv[2]))
