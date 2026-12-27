"""Read Weave10 GU receipts, pair scans, directed cases and prefix tests."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import csv
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from confluence.collect import CASES, line, fields, require, save
from grove.collect import branch
from reach.collect import summarize


def counters(text,hart):
    raw=fields(line(text,f'weave h={hart} '))
    raw['pairTimed']=raw.pop('timed')
    raw['pairAllocated']=raw.pop('allocated')
    raw['pairRetired']=raw.pop('retired')
    raw['pairIssued']=raw.pop('issued')
    return raw


def trial(folder,images,case):
    """The timer and the independently checked region file must agree."""
    require((folder/'pass.rc').read_text().strip()=='0',folder)
    text=(folder/'rtl.log').read_text()
    require('terrace cores=1 banks=8 line=64 reads=2 hit=1 mshr=3 delay=8/24/90 random=0 prefetch=0' in text,folder)
    region,summary=map(fields,(folder/'roi.txt').read_text().splitlines())
    raw=fields(line(text,'interval start=800016f4 '))
    require(all(region[k]==raw[k] for k in ('first','last','timed','clocks','hart','ipc')),case)
    require(all(region[k]==summary[k] for k in ('timed','ipc')) and
            region['clocks']==summary['makespan'],folder)
    require(fields(line(text,'relay h=0 '))['policy']=='0' and
            fields(line(text,'fold h=0 '))['mode']=='0',case)
    job=summarize(text,10)
    cpu=fields(line(text,'hart=0 '))
    for name in ('retired','traps','issue'):
        require(job['issued' if name=='issue' else name]==cpu[name]+',0',name)
    image=sha256((folder/'both.elf').read_bytes()).hexdigest()
    source=sha256((images/case/'code.elf').read_bytes()).hexdigest()
    window=fields(line(text,'window h=0 '))
    return dict(case=case,image=image,source=source,**region,**job,
                **{'window_'+k:v for k,v in window.items() if k!='h'},
                **{'branch_'+k:v for k,v in branch(text,1,True).items()},
                **counters(text,0)),text


def probes(root):
    for key in ('positive1','positive2','disabled','near','timer'):
        for memory in ('direct','cache'):
            if key=='timer':
                prefix='prefix-256-'+('0-ram' if memory=='direct' else '5-cache')
                file=root/'irq'/prefix
                program=file
            else:
                program=root/'pairs'/('weave-'+key)
                file=program.with_name(program.name+'-'+memory)
            text=file.with_suffix('.log').read_text()
            trap=fields(line(text,'trap h0 ')) if key=='timer' else {}
            digest=sha256(program.with_suffix('.elf').read_bytes()).hexdigest()
            for h in range(2 if key=='positive2' else 1):
                job=fields(line(text,f'hart={h} '))
                yield dict(test=key,memory=memory,elf=digest,cycles=job['cycles'],
                           retired=job['retired'],traps=job['traps'],
                           cause=trap.get('cause',''),pc=trap.get('pc',''),
                           **counters(text,h))


def collect(root,scan,images,out):
    out.mkdir(exist_ok=True,parents=True)
    with scan.open() as f:
        save(out,'pairs',list(csv.DictReader(f)))
    save(out,'probes',list(probes(root/'integrated')))
    save(out,'timed',[trial(root/'timed/weave-g1'/('1-'+c),images,c)[0] for c in CASES])


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    for key in ('root','scan','images','out'):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    collect(args.root,args.scan,args.images,args.out)
