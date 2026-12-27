"""Check the shared execution lab against both grant logs and the Rapids controls."""
import csv
import hashlib
from itertools import product
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
HASH={
    'cove':'459d10e227e30cd6120f4b632d7c7dd0713dcfc1a3c3271c11785f644e31831c',
    'harbor':'d30a3cb38e467580a5f9898e5ef3b0ad26743c52f7ddae6bd9ed4465300d99e8',
    'short':'e3dd7a61c9555ac088a57a2d4e0390fa8132f6a8ae79cc015e7de0430b68640e',
    'starts':'ea4b9da32c2166bf7b196952361d29e52501508673b23f830c8c76abe403e1a1',
}
PROGRAMS=('spread','lines','same','loop','conditional','turns','band')
MEMORY=('direct','cached','delayed')
PORTS={'cove':4,'harbor':2}


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def read(name):
    text=(ROOT/(name+'.csv')).read_text()
    if name in HASH:
        need(hashlib.sha256(text.encode()).hexdigest()==HASH[name],name)
    return [{k:int(v) if v.isdecimal() and len(v)<18 else v for k,v in r.items()}
            for r in csv.DictReader(text.splitlines())]


def buckets(rows):
    out={(r['case'],r['harts'],r['memory']):r for r in rows}
    need(len(out)==len(rows) and set(out)==set(product(PROGRAMS,[1,2],MEMORY)),'coverage')
    for k,r in out.items():
        ticks=r['cycles']
        need(r['harts']*r['payload']<=r['retired']<=ticks*10,'published work')
        need(r['issue0']+r['issue1']==r['grants']<=ticks*10,'shared positions')
        need(r['harts']==2 if r['mixed']>0 else r['harts']==1,'active harts')
        need(0<=r['longest42']<=r['both42']<=r['offer42']<=ticks,'transfers')
        need(r['both42']<=min(r['read4'],r['write2']),'simultaneous ports')
        need(4*r['read4']<=r['reads']<=4*ticks and 2*r['write2']<=r['writes']<=2*ticks,
             'memory accounting')
        need(10*r['ten']<=r['grants'] and 10*r['retire10']<=r['retired'],'full edges')
        need(0<=r['peak']<=48 and r['bytes']<=128*ticks,'delivery')
        need(r['payload']==out[k[0],1,'direct']['payload'],'input changed')
    return out


def verify_ports(a,b):
    old,new=map(buckets,(a,b))
    changed={k for k in new if old[k]!=new[k]}
    need(changed=={('band',2,'cached'),('band',2,'delayed')},'affected guests')
    for k in new:
        need(all(new[k][c]==old[k][c] for c in ('cycles','retired','grants')),'work or time')
    for table,ten in ((old,200),(new,81)):
        row=table['band',2,'cached']
        need((row['cycles'],row['grants'],row['ten'])==(18996,6476,ten),'same clock count')
    for h,mode,count in [(1,'direct',(143,95,95,95)),(1,'cached',(598,93,71,64)),
                         (2,'cached',(837,275,120,79)),(1,'delayed',(1506,400,0,0))]:
        r=new['loop',h,mode]
        need(tuple(r[c] for c in ('cycles','offer42','both42','longest42'))==count,'loop')
    need(new['spread',1,'cached']['both42']==68 and new['lines',1,'cached']['both42']==0,'banks')
    need(new['conditional',1,'direct']['branch4']==96 and
         new['turns',1,'direct']['turns2']==245,'transfer types')
    return new


def verify_starts(rows):
    starts={(r['preset'],r['work'],r['mode']):r for r in rows}
    need(len(rows)==len(starts)==16,'product cases')
    for task,m in product(('products','mixed','dual','split'),MEMORY[:2]):
        for core,w in PORTS.items():
            r=starts[core,task,m]
            need(r['width']==w and r['harts']==(2 if task in ('dual','split') else 1),'budget')
            g=[r[f'g{i}'] for i in range(5)]
            need(sum(g)==r['clocks'] and not any(g[w+1:]),'grant histogram')
            need(sum(i*k for i,k in enumerate(g))>=dict(products=128,mixed=64,dual=128,split=144)[task],
                 'missing grants')
            for field in ('elf','reference','interval0','interval1'):
                need(r[field]==starts['cove',task,'direct'][field],'matched payload')
    for name,full in [('cove',32),('harbor',64)]:
        r=starts[name,'products','direct']
        need(r['g0']==42 and r['g'+str(PORTS[name])]==full,'saturation')
    return starts


def verify_short(data,prior):
    old={(r['program'],r['ports']):r for r in prior if (r['grove'],r['fold'],r['weave'])==(1,3,1)}
    need(len({(r['preset'],r['work']) for r in data})==len(data)==4,'short rows')
    for r in data:
        width=PORTS[r['preset']]
        p=old[r['work'],width]
        need((width,r['elf'],r['clocks'],r['retired'])==
             (r['width'],p['elf'],p['cycles'],p['retired']),'inheritance')
        need(abs(r['retired']/r['clocks']-float(r['ipc']))<1e-8,'IPC')


def panel(rows):
    t=[r'\begin{tabular}{@{}llrrrr@{}}\hline',
       r'Harts & Memory & Clocks & Offered & Accepted & Longest run\\ \hline']
    for h,m in ((1,'direct'),(1,'cached'),(1,'delayed'),(2,'cached')):
        r=rows['loop',h,m]
        label=dict(direct='Direct',cached='Cached',delayed='Cached + 5')[m]
        cells=[str(h),label]+[format(r[k],',') for k in ('cycles','offer42','both42','longest42')]
        t.append(' & '.join(cells)+r'\\')
    return '\n'.join(t+[r'\hline\end{tabular}',''])


def verify(write=False):
    sample=verify_ports(read('cove'),read('harbor'))
    verify_starts(read('starts'))
    verify_short(read('short'),read('../rapids/short'))
    text=panel(sample)
    p=ROOT/'panels.tex'
    if write:
        p.write_text(text)
    need(text==p.read_text(),'regenerate table')
    print('Harbor10 checked 84 port runs, 16 launch runs and 4 inherited whole-image results.')


if __name__=='__main__':
    verify('--write' in sys.argv)
