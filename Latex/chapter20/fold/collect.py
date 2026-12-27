"""Retain facts from verified CPU runs, excluding images and private paths."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from confluence.collect import extract, fields, line, require, save
from relay.collect import guess


def counters(log, relay, fold):
    r = fields(line(log,'fold h=0 '))
    require(r.pop('mode')==str(fold) and r.pop('h')=='0', 'fold switches')
    return dict(policy=relay, mask=fold, **r, **guess(log,0,relay))


def solo(file, relay, mask):
    text = file.read_text()
    s = fields(line(text,'shared mode='))
    h = fields(line(text,'hart=0 '))
    require(s['retired']==h['retired']+',0' and s['issue']==h['issue']+',0', file)
    require(s['exit']==s['visible']=='1' and s['check']=='0' and h['traps']=='0', file)
    require(s['cycles']==h['cycles'], file)
    return dict(mode=s['mode'],**h,**counters(text,relay,mask))


def directed(direct, cached, out):
    data = []
    for folder in [direct, cached]:
        for log in sorted(folder.glob('*.log')):
            name, wait, mask = log.stem.split('-')
            r = solo(log,3,mask)
            body = log.with_suffix('.trace').read_text().splitlines()
            require(len(body)==int(r['retired']),log)
            sequence = '\n'.join(' '.join(x.split()[1:]) for x in body).encode()
            data.append(dict(test=name,wait=wait,**r,
                             elf=sha256((folder/(name+'.elf')).read_bytes()).hexdigest(),
                             stream=sha256(sequence).hexdigest()))
    save(out,'directed',data)


def whole(root, binary, out):
    data = []
    for f in sorted(root.glob('*.log')):
        policy, mask, wait = f.stem.split('-')
        r = solo(f,policy,mask)
        require(line(f.read_text(),'matched=')=='matched='+r['retired'],f)
        data.append(dict(test='fir',wait=wait,**r,elf=sha256(binary.read_bytes()).hexdigest()))
    save(out,'fir',data)


def gu(folder, images, relay, mask, case):
    g, h, d = extract(folder,images,'cached',case,1)
    log = (folder/'rtl.log').read_text()
    require('terrace cores=1 banks=8 line=64 reads=2 hit=1 mshr=3 delay=8/24/90 random=0 prefetch=0' in log, folder)
    key = dict(policy=relay,mask=mask)
    return dict(**key,**g), dict(**h[0],**counters(log,relay,mask)), [dict(**key,**p) for p in d]


def launches(timed, images, out):
    groups, harts, demands = [], [], []
    for r, m in [(0,0),(0,1),(0,2),(0,3),(2,3)]:
        for case in (['gzu','gzu-validation'] if m else ['gzu']):
            folder = timed/f'r{r}-f{m}'/f'1-{case}'
            g,h,d = gu(folder,images,r,m,case)
            groups.append(g)
            harts.append(h)
            demands.extend(d)
    for name,data in [('groups',groups),('threads',harts),('demand',demands)]:
        save(out,name,data)


if __name__=='__main__':
    ap = ArgumentParser(description=__doc__)
    for key in ['direct','cached','fir','binary','timed','images','out']:
        ap.add_argument(key,type=Path)
    a = ap.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    directed(a.direct,a.cached,a.out)
    whole(a.fir,a.binary,a.out)
    launches(a.timed,a.images,a.out)
