"""Join the checked one-shot cold suite with the eight-wide teaching control."""
from pathlib import Path
import csv
import hashlib
import re
import sys


def need(ok,why):
    if not ok:
        raise ValueError(why)


def single(text,label):
    row,=[x for x in text.splitlines() if x.startswith(label+' ')]
    return row


def fields(text,label):
    return {k:int(v) for k,v in re.findall(r'\b(\w+)=(\d+)(?= |$)',single(text,label))}


def dist(text,label,width,clocks):
    a=list(map(int,single(text,label).split()[1:]))
    need(len(a)==width+1 and min(a)>=0 and sum(a)==clocks,(label,clocks,a))
    return a


def area(a):
    return sum(k*n for k,n in enumerate(a))


def snapshot(text,prog,width,elf):
    need(text.count('shared mode=terrace check=0 ')==1 and
         ' exit=1 visible=1 ' in text,'held or failed guest')
    cache=single(text,'terrace')
    need(cache=='terrace cores=1 banks=8 line=64 reads=2 hit=1 mshr=3 delay=8/24/90 random=0 prefetch=0',
         'cache settings')
    need('relay h=0 policy=0 ' in text,'tentative values')
    one=fields(text,'hart=0')
    c=one['cycles']
    need(re.findall(r'^matched=(\d+)$',text,re.M)==[str(one['retired'])],'Spike length')
    need(f"cycles={c} retired={one['retired']},0 issue={one['issue']},0 " in single(text,'shared'),
         'hart attribution')
    groups=[dist(text,name,width,c) for name in ('issueTotal','commitTotal')]
    grants,commits=groups
    need(area(grants)==one['issue'] and area(commits)==one['retired'],'reconciliation')
    need(grants==dist(text,'issue0',width,c) and commits==dist(text,'retire0',width,c),
         'single context')
    zero=dist(text,'noCommit0',8,commits[0])
    need(zero[1]==0,'cannot be both full and idle')
    stats=dict(program=prog,width=width,elf=elf,cycles=c,retired=one['retired'],
               grants=one['issue'],redirects=one['redirects'],probes=one['probes'],
               retries=one['retries'],forwards=one['forwards'],replay=one['replay'],
               traps=one['traps'],occupancy=one['rows'])
    for label,g in zip(('grant','commit'),groups):
        stats.update({label+str(i):v for i,v in enumerate(g+[0]*(11-len(g)))})
    stats.update(zip(['inactive','fullPrefix','empty','waiting','done','load','store','branch','other'],zero))
    memory=fields(text,'hierarchy iLookup='+re.search(r'^hierarchy iLookup=(\d+)',text,re.M)[1])
    for key in ('dAlloc','l2Hit','l3Hit','ramRead','ramWrite','conflict','replay','full'):
        stats['cache_'+key]=memory[key]
    return stats


def telemetry(text):
    for expected in ('ahead h=0 mode=0 ','grove h=0 policy=1 ','fold h=0 mode=3 ',
                     'weave h=0 enabled=1 ','tide h=0 enabled=0 ','brook policy=0 ',
                     'estuary mode=1 '):
        need(expected in text,expected)
    clocks=fields(text,'hart=0')['cycles']
    supply=fields(text,'delivery')
    need(supply['width']==10,'width')
    calls=dist(text,'predictedTaken',2,clocks)
    r={'bytes':supply['bytes'],'taken2':calls[2]}
    for name,n in [('admitted',16),('decoded',10),('allocated',10),('buffered',48)]:
        bars=dist(text,name,n,clocks)
        r[name+'Empty'],r[name+'Full'],r[name+'Sum']=bars[0],bars[-1],area(bars)
    for group,cap in [('live',160),('unfinished',160),('controls',160),('loads',96),('stores',64)]:
        line=fields(text,'basin h=0 resource='+group)
        need(line['clocks']==clocks and line['cap']==cap,'window cap')
        r[group+'Sum'],r[group+'Peak'],r[group+'Full']=line['sum'],line['peak'],line['full']
    return r


def collect(first,second,prior,output,partial=False):
    ready=second/'runs/broad/all.csv'
    old={r['program']:r for r in csv.DictReader(prior.open()) if r['policy']=='0'}
    need(len(old)==22,'suite size')
    if not partial:
        fresh={r['program']:r for r in csv.DictReader(ready.open())}
        need(fresh.keys()==old.keys(),'matched programs')
    rows=[]
    for name,row in sorted(old.items()):
        a=first/'runs/classics'/name/'0'
        b=second/'runs/broad'/name
        if name in ('fir','coremark'):
            b=second/'runs/pilot-core-b'/(name+'-0')
        if partial and not (b/'pass.rc').is_file():
            continue
        need(all((d/'pass.rc').read_text().strip()=='0' for d in (a,b)),name)
        left=(a/'rtl.log').read_text()
        right=(b/'rtl.log').read_text()
        x=snapshot(left,name,8,row['elf'])
        y=snapshot(right,name,10,row['elf'])
        need(x['cycles']==int(row['cycles']) and x['grants']==int(row['issue']) and
             x['retired']==y['retired']==int(row['retired']),name)
        for k in ('redirects','probes','retries','forwards','replay','traps'):
            need(x[k]==int(row[k]),k)
        need(x['occupancy']==int(row['rows']) and x['traps']==y['traps'],'architectural events')
        counters=telemetry(right)
        need(counters['liveSum']==y['occupancy'],'summed occupancy')
        rows.extend([dict(x,**dict.fromkeys(counters,'')),dict(y,**counters)])
        if not partial:
            curr=fresh[name]
            need((row['elf'],str(y['cycles']),row['retired'])==
                 (curr['image'],curr['cycles'],curr['retired']),'wide receipt')
    if partial:
        print('Diagnostic subset checked',len(rows)//2,'of 22')
        return
    need(sum(r['retired'] for r in rows)==2*54836398,'whole count')
    with output.open('w',newline='') as f:
        w=csv.DictWriter(f,rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    print(output.name,hashlib.sha256(output.read_bytes()).hexdigest())


if __name__=='__main__':
    collect(*map(Path,sys.argv[1:5]),partial='--partial' in sys.argv[5:])
