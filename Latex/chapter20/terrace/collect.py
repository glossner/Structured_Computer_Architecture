"""Extract public numerical records from local Terrace logs. No trace files are copied."""
import argparse
import csv
from hashlib import sha256
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
KEYS = ('gzu', 'gzu-validation')
SHAPES = ('terrace', 'terrace-pair', 'terrace-three', 'terrace-narrow',
          'terrace-half', 'terrace-small')


def check(ok, item):
    if not ok:
        raise ValueError(item)


def write(path, records):
    rows = list(records)
    check(rows, path)
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def fields(text):
    return dict(re.findall(r'(\w+)=([\w.]+)', text))


def find(text, prefix):
    rows = [line for line in text.splitlines() if line.startswith(prefix)]
    check(len(rows) == 1, prefix)
    return fields(rows[0])


def pick(data, names):
    return {k: data[k] for k in names.split()}


def hist(text, part):
    rows = re.findall(r'^' + part + r' ld(\d) (\d+) (\d+) (\d+)$', text, re.M)
    check([r[0] for r in rows] == list('01234'), part)
    return ' '.join(v for r in rows for v in r[1:])


def stats(text):
    # Only whole-run request counters. At a time boundary a queued miss
    # may have entered in setup, then filled inside the measured interval.
    d = find(text, 'hierarchy iLookup=')
    window = find(text, 'timedHierarchy iLookup=')
    return {**d, 'hist': hist(text, 'hierarchy'),
            'timedHist': hist(text, 'timedHierarchy'),
            **{'roi_'+k: v for k, v in pick(window, 'iAlloc dAlloc snoopD l2Hit l3Hit peer ramRead '
                                             'dDirty l2Dirty ramWrite full coalesce mshrPeak busBlocked').items()}}


def bare(root):
    for width in (4, 8):
        for policy in (('cold', 'warm', 'hit3') if width == 4 else ('cold', 'warm')):
            for case in KEYS:
                d = root/f'c{width}-{policy}'/case
                log = (d/'rtl.log').read_text()
                meter = fields((d/'roi.txt').read_text())
                interval = find(log, 'interval ')
                finish = find(log, 'hart=0 ')
                check(all(interval[k] == meter[k] for k in ('first', 'last', 'timed', 'clocks', 'ipc')), d)
                check(finish['exit'] == '1' and finish['traps'] == '0' and
                      find(log, 'matched=')['matched'] == meter['records'] == finish['retired'], d)
                train = (root/f'c{width}-cold'/case/'addresses')
                warm = find(log, 'warm addresses=') if policy == 'warm' else {}
                check(int(warm.get('addresses', 0)) == (len(train.read_text().splitlines())
                                                       if warm else 0), d)
                check('error ' not in log and find(log, 'terrace ')['cores'] == '1', d)
                cfg = find(log, 'terrace ')
                check(cfg['delay'] == '8' and 'delay=8/24/90' in log and cfg['banks']=='8' and cfg['line']=='64', d)
                yield dict(width=width, policy=policy, case=case, hit=cfg['hit'], elf=digest(d/'code.elf'),
                           train=digest(train) if policy != 'hit3' else '', primed=warm.get('addresses', 0), primeClocks=warm.get('untimed', 0),
                           cycles=finish['cycles'], **meter, **stats(log))


def boot(root):
    d = root/'linux-linux'
    text = (d/'harts').read_text()
    uart = (d/'uart').read_text()
    for marker in ('OpenSBI v','Linux version ','Online CPUs 0-1',
                   'Pinned CPU0 status 0 CPU1 status 0','Both integer and FP checks passed',
                   'SUMMIT_SHELL_42_OK'):
        check(marker in uart, marker)
    hashes = [s.split()[0] for s in (d/'inputs').read_text().splitlines()]
    check(len(hashes)==5, 'boot manifest')
    inputs = dict(zip(('sim','firmware','kernel','dtb','initramfs'),hashes))
    h = [find(text,f'hart={i} ') for i in (0,1)]
    check(h[0]['cycles']==h[1]['cycles'] and all(e['stopped']=='1' for e in h), 'shell')
    counters = {f'{k}{i}': h[i][k] for i in (0,1) for k in ('retired','itlb','dtlb','traps','walk')}
    yield dict(**inputs, cycles=h[0]['cycles'], **counters, **find(text,'l2tlb='),
               **find(text,'hierarchy iLookup='), hist=hist(text,'hierarchy'))


def operating_system(root):
    for policy in ('direct', 'user'):
        for case in KEYS:
            d = root/f'{policy}-{case}'
            text = (d/'harts').read_text()
            uart = (d/'uart').read_text()
            expected = ['OpenSBI v', 'Linux version ', 'Online CPUs 0-1',
                        'Pinned CPU0 status 0 CPU1 status 0', 'Both integer and FP checks passed',
                        'COREMARK_CRC ', 'COREMARK_PASS', 'Linux CoreMark exit 0', 'SUMMIT_SHELL_42_OK']
            where = [uart.index(s) for s in expected]
            check(where == sorted(where), d)
            stamp = find(text, 'interval ')
            ref = find((root.parent/'logs'/f'uref-{case}').read_text(), 'user reference ')
            check(stamp['timed'] == ref['timed'] and all(int(stamp[k], 16) == int(ref[k], 16)
                                                          for k in ('start', 'stop')), d)
            crc = find(uart, 'COREMARK_CRC ')
            check(crc == find((root.parent/'logs'/f'qemu-{case}').read_text(), 'COREMARK_CRC '), case)
            hashes = [l.split()[0] for l in (d/'inputs').read_text().splitlines()]
            check(len(hashes) == 6, 'input manifest')
            inputs = dict(zip(('sim', 'firmware', 'kernel', 'dtb', 'initramfs', 'elf'), hashes))
            h = [find(text, f'hart={i} ') for i in (0, 1)]
            check(h[0]['cycles'] == h[1]['cycles'] and all(x['stopped'] == '1' for x in h), d)
            extra = {}
            for i in (0, 1):
                for key in ('retired', 'traps', 'itlb', 'dtlb', 'walk'):
                    extra[f'{key}{i}'] = h[i][key]
            if policy == 'user':
                traffic = stats(text)
                counts = pick(traffic, 'iAlloc dAlloc ramRead ramWrite peer conflict full mshrPeak replay '
                                       'roi_iAlloc roi_dAlloc roi_ramRead roi_ramWrite roi_l2Hit roi_l3Hit roi_peer')
            else:
                check('hierarchy ' not in text, d)
                counts = {}
            yield dict(policy='cached' if policy == 'user' else policy, case=case,
                       **inputs, **crc, **stamp, total=h[0]['cycles'], **extra, **counts)


def walk(root):
    for name in SHAPES:
        for p in sorted((root/name).glob('walk-*.log')):
            text = p.read_text()
            config = find(text, 'terrace ')
            if name == 'terrace-half':
                # Earlier driver printed its configured cap (two) even when
                # the RTL had a single read. Record the elaborated width.
                config['reads'] = '1'
            option = p.stem[5:] if '=' in p.stem else 'base'
            for traversal in range(2):
                line, = [s for s in text.splitlines() if s.startswith('walk ') and
                         f' pass={traversal} ' in s]
                yield dict(shape=name, option=option, **pick(config, 'cores banks line reads hit mshr'),
                           **fields(line))


def stride(root):
    for name in ('terrace', 'terrace-three', 'terrace-half'):
        for line in (root/name/'stride.log').read_text().splitlines():
            if line.startswith('stride '):
                yield dict(shape=name, **fields(line))


def streams(root):
    for name in ('8', '4', 'pair'):
        d = root/f'ports-{name}'
        for case in ('ports', 'subword', 'forward', 'selfmod', 'spill', 'evict96', 'evict2m', 'chase'):
            text = (d/f'{case}.log').read_text()
            for wait in (0, 5):
                part, text = text.split(f' wait={wait} matched=', 1)
                count, text = text.split('\n', 1)
                hart = find(part, 'hart=0 ')
                check(hart['exit'] == '1' and hart['retired'] == count, case)
                yield dict(core=name, case=case, wait=wait, matched=count, clocks=hart['cycles'],
                           **find(part, 'hierarchy iLookup='), hist=hist(part, 'hierarchy'))


def chase(root):
    for kib in (32, 96, 128, 512, 3072, 6144, 8192):
        d = root/'ports-pair'
        text = (d/('chase.log' if kib == 32 else f'chase-{kib}.log')).read_text()
        part, suffix = text.split(' wait=0 matched=', 1)
        count = suffix.splitlines()[0]
        hart = find(part, 'hart=0 ')
        check(hart['exit'] == '1' and hart['retired'] == count, kib)
        yield dict(kib=kib, elf=digest(d/f'chase-{kib}k.elf'), retired=count, clocks=hart['cycles'],
                   **find(part, 'hierarchy iLookup='))


def probes(root):
    for name in SHAPES:
        d = root/name
        for log in sorted([d/'build.log', *d.glob('push-*.log')]):
            text = log.read_text()
            hot = find(text, 'hot ') if '\nhot ' in text else {}
            pressure = find(text, 'pressure ')
            yield dict(shape=name, option='base' if log.name == 'build.log' else log.stem[5:],
                       concurrent=hot.get('simultaneous', ''), **find(text, 'victims '), **pressure)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('runs', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--group', choices=('boot', 'bare', 'linux', 'probes', 'walk', 'stride', 'chase', 'streams'))
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for key, collect in [('boot', boot), ('bare', bare), ('linux', operating_system), ('walk', walk),
                         ('stride', stride), ('chase', chase), ('streams', streams), ('probes', probes)]:
        if not args.group or args.group == key:
            rows = list(collect(args.runs))
            # Direct memory has no corresponding cache events.
            if key == 'linux':
                rows.sort(key=lambda x: x['policy'])
            write(args.out/f'{key}.csv', rows)
            print(key, len(rows))
