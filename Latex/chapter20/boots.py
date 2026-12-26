"""Collect UART milestones and the final two-hart counters without copying logs."""
from argparse import ArgumentParser
from pathlib import Path
import hashlib
import re

from evidence import check, save

# Hardware sources. The harness and firmware recipe are identified in README.
MACHINES = {
    'Control': ('b6555ccfa7218d93666ffd77495fc959b6e3eeca','basic'),
    'Spatial': ('c11783fcdd6eb72a4bc4a819ee4813cddd94a36a','basic'),
    'Protected': ('9956a4ead737edaa7ad197d7a5984d5fde47fcaa','extended'),
    'GuardedTwin': ('bbb7d561fb5ee3aee912112df6c1dee695219df7','extended'),
}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def collect(machine, logs, image, firmware, kernel, revision=None):
    source, workload = MACHINES[machine] if revision is None else revision
    text = (logs/'uart').read_text(errors='replace')
    messages = ['OpenSBI v1.6','Linux version 6.12.60','Online CPUs 0-1',
                'Pinned CPU0 status 0 CPU1 status 0','Both integer and FP checks passed']
    if workload == 'extended':
        messages += ['Matrix 0 status 0 Matrix 1 status 0', 'BusyBox gzip round trip passed']
    messages += ['BusyBox v1.37.0','echo SUMMIT_SHELL_$((6*7))_OK','SUMMIT_SHELL_42_OK']
    offset = 0
    for m in messages:
        i = text.find(m, offset)
        check(i >= 0, (machine,m))
        offset = i + len(m)
    check('Kernel panic' not in text, machine)
    counters = (logs/'harts').read_text()
    result = dict(machine=machine, hardware=source, workload=workload, tick=4,
                  firmware_sha256=digest(firmware), kernel_sha256=digest(kernel),
                  dtb_sha256=digest(image/'machine.dtb'), initrd_sha256=digest(image/'initrd'))
    if machine in ('Control','Protected'):
        m = re.findall(r'^hart=(\d) cycles=(\d+) retired=(\d+) traps=(\d+).*stopped=1$',counters,re.M)
        check([r[0] for r in m]==['0','1'] and m[0][1]==m[1][1], machine)
        _,cycles,r0,t0 = m[0]
        _,_,r1,t1 = m[1]
        mixed = eight = ''
    else:
        m = re.findall(r'^cycles=(\d+) retired=(\d+),(\d+) issue=\d+,\d+ mixed=(\d+) '
                       r'all8=(\d+) traps=(\d+),(\d+)',counters,re.M)
        check(len(m)==1,machine)
        cycles,r0,r1,mixed,eight,t0,t1 = m[0]
        check(int(eight)<=int(mixed)<=int(cycles),machine)
    check(all(int(v)>0 for v in (r0,r1,t0,t1)),machine)
    fp = re.search(r'^fp=(\d+),(\d+) fpMixed=(\d+) fpFull=(\d+)',counters,re.M)
    if machine=='GuardedTwin':
        check(fp is not None,machine)
    return dict(result,cycles=cycles,retired0=r0,retired1=r1,traps0=t0,traps1=t1,
                mixed_issue=mixed,eight_issue=eight,
                fast_fp=(int(fp[1])+int(fp[2])) if fp else '')


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('firmware',type=Path)
    p.add_argument('kernel',type=Path)
    p.add_argument('basic',type=Path)
    p.add_argument('extended',type=Path)
    p.add_argument('logs', type=Path, help='Parent of the four boot.sh output directories')
    p.add_argument('--seip', action='store_true',
                   help='read linux and extra logs on the corrected protected hart instead')
    a = p.parse_args()
    if a.seip:
        source = '5fd3a9fe78d34df928ba21171391d3d8d44d5488'
        rows = [collect('Protected', a.logs/subfolder, getattr(a,kind),
                        a.firmware, a.kernel, (source,kind))
                for kind,subfolder in (('basic','linux'),('extended','extra'))]
        save('crest/boots.csv',rows)
        raise SystemExit(0)
    rows = [collect(key, a.logs/key, getattr(a,kind),a.firmware,a.kernel)
            for key,(_,kind) in MACHINES.items()]
    save('systems.csv',rows)
