"""Collect Reach8 and Reach10 bandwidth counters without distributing programs."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from confluence.collect import CASES, line, fields, require, save
from grove.collect import branch
from fold.collect import counters

HIST=('admitted','buffered','decoded','allocated','predictedTaken','issueTotal','commitTotal')


def summarize(text,w):
    s=fields(line(text,'shared mode='))
    d=fields(line(text,'delivery bytes='))
    require(d['width']==str(w) and s['exit']==s['visible']=='1' and s['check']=='0', s)
    bins={k:line(text,k+' ').split(' ',1)[1] for k in HIST}
    return dict(**d,mode=s['mode'],cycles=s['cycles'],issued=s['issue'],retired=s['retired'],
                traps=s['traps'],mixed=s['mixed'],maxGrants=s['all'+str(w)],**bins)


def directed(root,w):
    for key in ('band1','band2','turns1','turns2','drain1','mixed2'):
        digest=sha256((root/(key+'.elf')).read_bytes()).hexdigest()
        ref=sha256((root/(key+'.spike')).read_bytes()).hexdigest()
        for memory in ('direct','terrace'):
            text=(root/f'{key}-{memory}.log').read_text()
            data=summarize(text,w)
            require(data['mode']==memory,key)
            yield dict(test=key,elf=digest,reference=ref,**data)


def pilot(fir,root,verified,w):
    for key in ('coremark','fir'):
        elf=sha256((verified/key/'code.elf').read_bytes()).hexdigest()
        for mask,p in ([(0,0),(0,1),(0,2)] if key=='coremark' else [(0,0),(3,2)]):
            if key=='coremark':
                d=root/f'reach-{w}-a-g{p}f0w0t0b0'
                require((d/'pass.rc').read_text().strip()=='0',d)
                text=(d/'rtl.log').read_text()
                config=(d/'config').read_text().splitlines()
                require(elf==config[1].split()[0] and f'SUMMIT_GROVE={p}' in config,d)
            else:
                text=(fir/f'{mask}-{mask}-{p}.log').read_text()
            record=summarize(text,w)
            require(line(text,'matched=')=='matched='+record['retired'].split(',')[0],key)
            yield dict(program=key,elf=elf,grove=p,redirects=fields(line(text,"hart=0 "))["redirects"],**counters(text,mask,mask),
                       **branch(text,p),**record)


def launches(root,images,w):
    for case in CASES:
        d=root/f'w{w}-g1'/('1-'+case)
        require((d/'pass.rc').read_text().strip()=='0',d)
        text=(d/'rtl.log').read_text()
        require('terrace cores=1 banks=8 line=64 reads=2 hit=1 mshr=3 delay=8/24/90 random=0 prefetch=0' in text,d)
        timer,total=(d/'roi.txt').read_text().splitlines()
        h=fields(timer)
        top=fields(total)
        driver=fields(line(text,'interval start=800016f4 '))
        require(all(h[k]==driver[k] for k in ('first','last','timed','clocks','hart','ipc')),d)
        require(h['clocks']==top['makespan'] and h['timed']==top['timed'] and h['ipc']==top['ipc'],d)
        demand=[]
        for kind in ('early','check','store'):
            traffic=fields(line(text,'demand h=0 kind='+kind+' '))
            demand.append(dict(width=w,case=case,**traffic))
        job=summarize(text,w)
        cpu=fields(line(text,'hart=0 '))
        for k in ('retired','traps','issue'):
            key=k if k!='issue' else 'issued'
            require(job[key]==cpu[k]+',0',k)
        probe=fields(line(text,'window h=0 '))
        cache=fields(line(text,'hierarchy iLookup='))
        require(fields(line(text,'fold h=0 '))['mode']=='0',case)
        require(fields(line(text,'relay h=0 '))['policy']=='0',case)
        yield (dict(case=case,sampled=fields(line(text,'shared mode='))['sampled'],source=sha256((images/case/'code.elf').read_bytes()).hexdigest(),
                    image=sha256((d/'both.elf').read_bytes()).hexdigest(),**h,**job,
                    **{'window_'+k:v for k,v in probe.items() if k!='h'},**cache),
               dict(width=w,case=case,grove=1,**branch(text,1,True)), demand)


def collect(root,images,verified,short,out,include_timed=True):
    out.mkdir(parents=True,exist_ok=True)
    probes,cold,groups,stats,traffic=[],[],[],[],[]
    for w in (8,10):
        probes.extend(directed(root/f'{w}-a',w))
        cold.extend(pilot(root/f'fir-reach{w}',short,verified,w))
        if include_timed:
            for g,s,d in launches(root/'timed',images,w):
                groups.append(g)
                stats.append(s)
                traffic.extend(d)
    save(out,'directed',probes)
    save(out,'cold',cold)
    if include_timed:
        save(out,'groups',groups)
        save(out,'timed',stats)
        save(out,'demand',traffic)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    for k in ('root','images','verified','short','out'):
        parser.add_argument(k,type=Path)
    a=parser.parse_args()
    collect(a.root,a.images,a.verified,a.short,a.out)
