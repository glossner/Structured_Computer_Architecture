"""Verify scoped evidence and generate the Terrace panels for Chapter 20."""
from argparse import ArgumentParser
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES = ('gzu', 'gzu-validation')
USER = {
    'gzu': ('326788000dced03904c8c10b8c35efa50b64ddb8ae1958842e9e38921a007ade',
            '0xe9f5 0xe714 0x1fd7 0x8e3a 0x988c'),
    'gzu-validation': ('81eb1e7a3f29728bf269f314c9da4e96736b9da693b1db5c0d3561161bdb94bb',
                       '0x18f2 0xe3c1 0x0747 0x8d84 0x844d')
}
SHAPES = {'terrace': (8,64,2), 'terrace-half': (4,32,1), 'terrace-pair': (8,64,2),
          'terrace-small': (8,64,2), 'terrace-narrow': (8,64,2), 'terrace-three': (8,64,2)}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def read(name):
    with (ROOT/f'{name}.csv').open() as f:
        return list(csv.DictReader(f))


def index(rows, keys):
    result = {}
    for row in rows:
        key = tuple(row[k] for k in keys.split())
        check(key not in result, ('duplicate', key))
        result[key] = row
    return result


def numbers(row, keys):
    return tuple(int(row[k]) for k in keys.split())


def line(*cells):
    return ' & '.join(f'{item:,}' if isinstance(item, int) else str(item) for item in cells) + r' \\'


def panel(name, rows):
    return '\\newcommand{\\Terrace'+name+'}{%\n'+'\n'.join(rows)+'\n}\n'


def interval(row):
    first, last, clocks, timed = numbers(row, 'first last clocks timed')
    check(0 < first <= last and last-first+1 == clocks and timed > 0, 'retirement bracket')
    check(abs(timed/clocks-float(row['ipc'])) <= 0.00000000051, 'IPC')
    return clocks, timed/clocks


def ports(r, name='hist'):
    bins = list(map(int, r[name].split()))
    check(len(bins) == 15 and min(bins) >= 0, '4 by 2 histogram')
    check(sum(bins) == int(r['clocks' if name == 'timedHist' or 'cycles' not in r else 'cycles']),
          'unaccounted clock')
    if name == 'hist':
        writes = sum((k % 3)*v for k, v in enumerate(bins))
        loads = sum((k // 3)*v for k, v in enumerate(bins))
        check((writes, loads+writes) == numbers(r, 'writes dAccept'), 'accepted data requests')
    return bins[-1]


def traffic(row):
    check(0 <= int(row['mshrPeak']) <= 24, 'miss records')
    check(int(row['iLookup']) >= int(row['iHit']) and
          int(row['dLookup']) >= int(row['dHit']), 'lookups')
    requests = sum(numbers(row, 'iAlloc dAlloc'))
    fills = sum(numbers(row, 'snoopD l2Hit l3Hit peer ramRead'))
    check(0 <= requests-fills <= int(row['mshrPeak'])+1, 'outstanding fills')
    check(int(row['merged']) <= int(row['writes']), 'store merge')


def capacity(rows):
    walk = index(rows, 'shape option kib pass')
    for (shape, option, kib, n), r in walk.items():
        banks, size, reads, nodes, clocks, retries = numbers(r, 'banks line reads nodes clocks retries')
        check((banks, size, reads) == SHAPES[shape], 'bank geometry')
        check((r['cores'] == '2') == (shape == 'terrace-pair'), 'physical core share')
        check(nodes*size == int(kib)*1024 and clocks == nodes+retries, 'walk length')
        check(n in ('0', '1') and (shape, option, kib, str(1-int(n))) in walk, 'two passes')
        l2, l3, ram = numbers(r, 'l2 l3 dram')
        if option != 'TERRACE_PREFETCH=1':
            check(0 <= l2+l3+ram <= nodes, 'distinct demand fills')
            check(clocks == int(r['hit'])*nodes+9*l2+25*l3+91*ram, 'serialized delay')
            if n == '0':
                check(ram == nodes, 'cold walk')
    check(len(walk) == 88 and {key[0] for key in walk} == set(SHAPES), 'footprint matrix')
    def cost(shape, kib):
        r = walk[shape, 'base', str(kib), '1']
        t, nodes = numbers(r, 'clocks nodes')
        check(t % nodes == 0, 'fractional base cost')
        return t//nodes
    values = []
    for kib in (32, 80, 96, 128, 512, 3072, 6144, 8192):
        values.append(line(kib, cost('terrace-small', kib), cost('terrace-narrow', kib),
                           cost('terrace', kib), cost('terrace-pair', kib)))
    check([cost('terrace', k) for k in (96,128,3072,6144)] == [1,10,26,92], 'latency steps')
    check(cost('terrace-pair', 6144) == 26, 'LLC scaling')
    check([int(walk['terrace', key, '128', '1']['clocks']) for key in
           ('base', 'TERRACE_L1=3', 'TERRACE_PREFETCH=1', 'TERRACE_RANDOM=1')]
          == [20480,24576,18433,10760], 'sensitivity')
    return panel('Walk', values)


def directed():
    stride = index(read('stride'), 'shape lines')
    check(len(stride) == 12, 'stride matrix')
    rows = []
    for count in (3, 4, 6, 7):
        times = []
        for shape, ways in (('terrace-three',3), ('terrace',6), ('terrace-half',6)):
            item = stride[shape, str(count)]
            n, t, alloc, l2, l3, ram = numbers(item, 'nodes clocks alloc l2 l3 dram')
            check(n == 16*count and l3 == ram == 0 and alloc == l2 == n*(count > ways)
                  and t == n+9*l2, 'associativity')
            times.append(t)
        rows.append(line(count, n, *times[:2]))
    probes = index(read('probes'), 'shape option')
    check(len(probes) == 10, 'port controls')
    for (shape, opt), r in probes.items():
        depth, peak, full = numbers(r, 'depth peak full')
        check(peak == depth and full == 12-peak, 'miss pressure')
        if shape != 'terrace-half' and opt != 'TERRACE_L1=3':
            check(int(r['concurrent']) == 2048, 'hot bandwidth')
    check(numbers(probes['terrace-pair','base'], 'd l2 ram peer') == (56,48,36,2), 'migration')
    streams = index(read('streams'), 'core case wait')
    check(len(streams) == 48, 'directed streams')
    for name in ('subword', 'forward', 'selfmod', 'ports', 'evict96', 'evict2m', 'spill', 'chase'):
        reference = streams['8', name, '0']['matched']
        for core in ('4', '8', 'pair'):
            for delay in ('0', '5'):
                r = streams[core, name, delay]
                check(reference == r['matched'], 'different architectural stream')
                traffic(r)
                ports(r)
                if name == 'spill':
                    check(int(r['ramWrite']) > 0, 'backing store never reached')
    peak = streams['8','ports','0']
    check(ports(peak) == 2035 and numbers(peak,'matched clocks') == (12566,2789), 'mixed ELF')
    cases = []
    for r in read('chase'):
        traffic(r)
        k, count, clocks, l2, l3, ram, writes = numbers(r, 'kib retired clocks l2Hit l3Hit ramRead ramWrite')
        check(8*(k*16) < count < 8*(k*16)+32, 'RV64 chain work')
        cases.append(line(k, count, clocks, l2, l3, ram, writes))
    check(len(cases) == 7 and numbers(read('chase')[-1], 'retired ramWrite') == (1048599,131072),
          'large ELF')
    return panel('Stride', rows) + panel('Chase', cases)


def memory(rows, control):
    bare = index(rows, 'width policy case')
    check(len(bare) == 10, 'bare matrix')
    summary, events = [], []
    for width in ('4', '8'):
        direct = [control['crest'+width, case] for case in CASES]
        policies = ['direct', 'cold', 'warm']
        if width == '4':
            policies.append('hit3')
        for policy in policies:
            times = []
            for case, ref in zip(CASES, direct):
                if policy == 'direct':
                    clocks = int(ref['clocks'])
                    ipc = int(ref['timed'])/clocks
                else:
                    r = bare[width, policy, case]
                    clocks, ipc = interval(r)
                    check(r['elf'] == ref['image'] and r['records'] == ref['retired'], 'same ELF and stream')
                    check(numbers(r,'begin end timed') == numbers(ref,'begin end timed'), 'ROI')
                    check(int(r['last']) < int(r['cycles']), 'timer outside harness')
                    cold = bare[width, 'cold', case]
                    check(int(r['hit']) == (3 if policy == 'hit3' else 1), 'hit delay')
                    if policy == 'hit3':
                        check(not r['train'] and int(r['hitWait']) > 0, 'pin-delay control')
                    else:
                        check(r['train'] == cold['train'] and len(r['train']) == 64, 'warm inputs')
                    expected = sum(numbers(cold, 'iAlloc dAlloc')) if policy == 'warm' else 0
                    check(int(r['primed']) == expected and (int(r['primeClocks']) > 0) == bool(expected),
                          'untimed priming')
                    traffic(r)
                    ports(r)
                    ports(r, 'timedHist')
                    if case == 'gzu':
                        events.append(line(width, policy, *numbers(r,'iAlloc dAlloc ramRead conflict replay mshrPeak'),
                                           ports(r)))
                times.extend((clocks, f'{ipc:.4f}'))
            summary.append(line(width, policy, *times, f"{int(direct[0]['clocks'])/times[0]:.4f}"))
    # Reconcile the whole-program and timer-only examples in the text.
    cold, warm = (bare['8', k, 'gzu'] for k in ('cold', 'warm'))
    check((ports(cold), ports(cold, 'timedHist')) == (51, 50), 'mixed port boundaries')
    saved = int(cold['cycles']) - int(warm['cycles'])
    check(saved == 15859 and int(warm['primeClocks'])-saved == 11475, 'prime cost')
    check(int(cold['clocks'])-int(warm['clocks']) == 7639, 'prime interval')
    return panel('Bare',summary) + panel('Traffic',events)


def boot(r):
    ports(r)
    traffic(r)
    ref = next(s for s in read('../crest/boots') if s['workload']=='basic')
    check([r[k] for k in ('firmware','kernel','dtb','initramfs')] ==
          [ref[k+'_sha256'] for k in ('firmware','kernel','dtb','initrd')], 'basic boot inputs')
    misses = sum(numbers(r,'itlb0 dtlb0 itlb1 dtlb1'))
    served = sum(numbers(r,'l2tlb walks'))
    check(misses == served == 225380, 'translation accounting')
    check(numbers(r,'cycles l2tlb walks')==(170002074,121961,103419), 'boot milestone')
    check(numbers(r,'l2Hit l3Hit peer ramRead ramWrite')==(354800,87232,750622,191634,64155),
          'backing traffic')


def users(rows, control):
    jobs = index(rows, 'policy case')
    check(len(jobs) == 4, 'Linux matrix')
    summary = []
    for case in CASES:
        for policy in ('direct', 'cached'):
            r = jobs[policy,case]
            check(r['elf'] == USER[case][0], 'wrong user payload')
            check(' '.join(r[k] for k in ('seed','list','matrix','state','final')) == USER[case][1], 'CRC')
            check(r['timed'] == control['crest8',case]['timed'], 'Spike U count')
            check(r['start'] == '2801712' and r['stop'] == '2801718', 'user PCs')
            check(r['hart'] in ('0','1') and int(r['last']) < int(r['total']), 'hart or timer')
            check(all(r[k] == jobs['direct',case][k] and len(r[k]) == 64 for k in
                      ('sim','firmware','kernel','dtb','initramfs','elf')), 'unmatched Linux pair')
            check(bool(r['ramRead']) == (policy=='cached'), 'missing or invented traffic')
            check(all(int(r[k]) > 0 for k in ('retired0','retired1','traps0','traps1')), 'two-hart boot')
            clocks, ipc = interval(r)
            summary.append(line('P' if case=='gzu' else 'V', policy, int(r['timed']), clocks,
                                f'{ipc:.4f}', *numbers(r,'tlb2 ptw total')))
    direct, cached = (jobs[k,'gzu'] for k in ('direct','cached'))
    check(numbers(cached, 'roi_peer roi_ramRead') == (85796, 16), 'Linux interval traffic')
    check(int(cached['clocks'])-int(direct['clocks']) == 1814473 and
          int(cached['total'])-int(direct['total']) == 26846149, 'Linux measurement boundary')
    return panel('Linux', summary)


def render():
    smoke, = read('boot')
    boot(smoke)
    control = index(read('../crest/direct'), 'core key')
    return (capacity(read('walk')) + directed() + memory(read('bare'),control)
            + users(read('linux'),control))


def verify(write=False):
    path = ROOT/'panels.tex'
    actual = render()
    if write:
        path.write_text(actual)
    check(actual == path.read_text(), 'rebuild Terrace panels with report.py --write')
    print('Terrace GU100, Linux, transfer histograms, bank pressure and footprint checks passed')


if __name__ == '__main__':
    p = ArgumentParser()
    p.add_argument('--write', action='store_true')
    verify(p.parse_args().write)
