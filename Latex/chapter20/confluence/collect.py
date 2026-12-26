"""Extract the numerical records from completed duet.py runs, without traces."""
from argparse import ArgumentParser
import csv
from hashlib import sha256
from pathlib import Path
import re

MODES = ('static','direct','cached')
CASES = ('gzu','gzu-validation')


def require(ok, why):
    if not ok:
        raise ValueError(why)


def fields(line):
    return dict(re.findall(r'(\w+)=([\w.,-]+)',line))


def line(text, key):
    hit, = [x for x in text.splitlines() if x.startswith(key)]
    return hit


def save(root, name, rows):
    with (root/(name+'.csv')).open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def extract(folder, images, mode, case, n):
    # Use only logs from a zero exit of duet.py and its reference processes.
    require((folder/'pass.rc').read_text().strip()=='0', folder)
    log = (folder/'rtl.log').read_text().replace(r'\n','\n')
    roi = (folder/'roi.txt').read_text().splitlines()
    require(len(roi)==n+1, folder)
    total = fields(roi[-1])
    spatial = mode=='static'
    header = fields(line(log,'cycles=' if spatial else 'shared mode='))
    require(header['traps']=='0,0' and header['exit']==header['visible']=='1', folder)
    if not spatial:
        require(header['mode']==('direct' if mode=='direct' else 'terrace')
                and header['check']=='0', folder)
    key = dict(mode=mode,case=case,harts=n)
    run = dict(key, source=sha256((images/case/'code.elf').read_bytes()).hexdigest(),
               image=sha256((folder/'both.elf').read_bytes()).hexdigest(),
               timed=total['timed'],makespan=total['makespan'],ipc=total['ipc'])
    for k in ('cycles','mixed','all8','issue','retired'):
        run[k] = header[k]
    harts, demands = [], []
    for h in range(n):
        timing = fields(roi[h])
        require(int(timing['hart'])==h, folder)
        row = dict(key, **timing)
        counts = {}
        if not spatial:
            a = fields(line(log,f'interval start={0x800016f4+h*0x1000000:x} '))
            require(all(a[k]==timing[k] for k in ('hart','first','last','timed','clocks','ipc')), folder)
            counts = fields(line(log,f'hart={h} '))
            require(counts['retired']==header['retired'].split(',')[h]
                    and counts['issue']==header['issue'].split(',')[h],folder)
        for k in ('mixedAbove4','maxGap','replay','probes','retries','forwards','redirects','rows'):
            row[k] = counts.get(k,'')
        for k in ('issue','retire','noCommit'):
            row[k+'Hist'] = '' if spatial else line(log,f'{k}{h} ').split(' ',1)[1]
        harts.append(row)
        if mode!='direct':
            for phase in ('early','check','store'):
                payload = fields(line(log,f'demand h={h} kind={phase} '))
                demands.append(dict(key,**payload))
    extra = {}
    if spatial:
        for name in ('backingWrites=','secondaryHits=','icFills=','clears='):
            extra.update(fields(line(log,name)))
        extra.update(header)
    elif mode=='cached':
        extra = fields(line(log,'hierarchy iLookup='))
        extra['sampled'] = header['sampled']
    for k in ('loads','stores','hit','forward','fills','l2','mshr','full','contended','stalls',
              'peakLoads','peakStores','backingWrites','pendingStores','secondaryHits','icFills',
              'splitCycles','clears','lostL1','lostL2','iLookup','iHit','dLookup','dHit','iAlloc',
              'dAlloc','snoopD','l2Hit','l3Hit','peer','ramRead','dDirty','l2Dirty','ramWrite',
              'conflict','coalesce','mshrPeak','replay','busBlocked','hitWait','dAccept','writes',
              'merged','secondary','prefetch','sampled'):
        run[k] = extra.get(k,'')
    for k in ('issueTotal','commitTotal'):
        run[k] = '' if spatial else line(log,k+' ').split(' ',1)[1]
    return run,harts,demands


def collect(runs, images, out):
    groups,threads,phases = [],[],[]
    for key in CASES:
        for mode in MODES:
            for n in (1,2):
                base = runs/f'{mode}-{n}-{key}'
                g,t,p = extract(base,images,mode,key,n)
                groups.append(g)
                threads.extend(t)
                phases.extend(p)
    out.mkdir(exist_ok=True,parents=True)
    for name,rows in [('groups',groups),('threads',threads),('demand',phases)]:
        save(out,name,rows)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('runs',type=Path)
    parser.add_argument('images',type=Path)
    parser.add_argument('out',type=Path)
    opt = parser.parse_args()
    collect(opt.runs,opt.images,opt.out)
