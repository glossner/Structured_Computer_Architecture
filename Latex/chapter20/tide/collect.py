"""Rebuild Tide10 tables from completed Summit simulation directories."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from confluence.collect import CASES, fields, line, require, save
from weave.collect import trial


def probes(root):
    for directory in ('tests','faults','peer'):
        for logfile in sorted((root/directory).glob('*.log')):
            text=logfile.read_text()
            name=logfile.stem
            program,service=(('peer',name) if directory=='peer' else name.split('-')[:2])
            mode=service in ('cache','terrace')
            digest=sha256((logfile.parent/(program+'.elf')).read_bytes()).hexdigest()
            shared=fields(line(text,'shared mode='))
            require(shared['mode']==('terrace' if mode else 'direct') and
                    shared['exit']==shared['visible']=='1',name)
            for hart in range(2 if directory=='peer' else 1):
                cpu=fields(line(text,f'hart={hart} '))
                stats=fields(line(text,f'tide h={hart} '))
                if directory=='tests':
                    require(stats['enabled']==name.split('-')[-1],name)
                record=dict(test=program,memory=shared['mode'],elf=digest,cycles=cpu['cycles'],
                            retired=cpu['retired'],traps=cpu['traps'],**stats)
                yield record


def events(root):
    for mode in ('ram','cache'):
        text=(root/f'faults/deny-{mode}.log').read_text()
        def one(pattern):
            result,=re.findall(pattern,text,re.M)
            return result
        revoked=one(r'^revoked h=0 cycle=(\d+) word=80010000$')
        start=one(r'^early h0 cycle=(\d+) addr=80010000 value=0$')
        require(start==revoked,'revocation')
        retry=one(r'^replay cycle=(\d+) slot=\d+ addr=80010000 write=0$')
        fault,pc=one(r'^trap h0 cycle=(\d+) pc=(\w+) cause=5 tval=80010000$')
        text=(root/'peer.log').read_text()
        order=one('^'+mode+r' \[([\d, ]+)\] peer write, replay and dependent store checked$')
        early,store,other,read,dependent=order.split(', ')
        yield dict(service=mode,revoked=revoked,retry=retry,fault=fault,pc=pc,
                   early=early,store=store,other=other,read=read,dependent=dependent)


def collect(root,images,out):
    out.mkdir(exist_ok=True,parents=True)
    save(out,'probes',list(probes(root/'late')))
    save(out,'events',list(events(root/'late')))
    data=[]
    for case in CASES:
        r,text=trial(root/'timed/tide-g1'/('1-'+case),images,case)
        stats=fields(line(text,'tide h=0 '))
        r.update({'tide_'+k:v for k,v in stats.items()})
        data.append(r)
    save(out,'timed',data)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    for key in ('root','images','out'):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    collect(args.root,args.images,args.out)
