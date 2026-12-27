"""Cold single-hart workload comparison. Derive all ratios from integer counts."""
from pathlib import Path
from statistics import geometric_mean
import csv
import hashlib
import sys


HERE=Path(__file__).resolve().parent
ZERO=('inactive','fullPrefix','empty','waiting','done','load','store','branch','other')
DEPTHS={'live':160,'controls':160,'loads':96,'stores':64,'unfinished':160}
EXPECTED='d667d8cd3c86bc4f9c1a61fe0a4d4bef4d90cbfb349578159b5047163330ba37'


def need(ok,why):
    if not ok:
        raise ValueError(why)


def read():
    text=(HERE/'experiments.csv').read_text()
    need(hashlib.sha256(text.encode()).hexdigest()==EXPECTED,'measurements')
    return [{k:(int(v) if v and k not in ('elf','program') else v) for k,v in r.items()}
            for r in csv.DictReader(text.splitlines())]


def check(rows,base):
    prior={r['program']:r for r in base if int(r['policy'])==0}
    by={(s['program'],s['width']):s for s in rows}
    need(len(rows)==len(by)==2*len(prior)==44 and
         set(by)=={(k,w) for k in prior for w in (8,10)},'coverage')
    for (name,w),s in by.items():
        old=prior[name]
        c=s['cycles']
        need(old['elf']==s['elf'] and int(old['retired'])==s['retired'],'work')
        need(s['traps']==int(old['traps']),'exceptions')
        if w==8:
            need(c==int(old['cycles']) and s['grants']==int(old['issue']),'old counters')
        need(c>0 and all(v>=0 for v in s.values() if isinstance(v,int)),'nonnegative')
        for stem,field in [('grant','grants'),('commit','retired')]:
            v=[s[stem+str(i)] for i in range(11)]
            need(sum(v)==c and sum(v[w+1:])==0,'clocks')
            need(sum(i*n for i,n in enumerate(v))==s[field],'weighted count')
        need(sum(s[z] for z in ZERO)==s['commit0'] and s['fullPrefix']==0,'idle categories')
        waste=(w*c-s['retired'])
        partial=sum((w-i)*s[f'commit{i}'] for i in range(1,w))
        need(w*s['commit0']+partial==waste,'unused slots')
        if w==10:
            need(s['liveSum']==s['occupancy'],'capacity')
            for tag,n in DEPTHS.items():
                k,b,p=s[tag+'Full'],s[tag+'Sum'],s[tag+'Peak']
                need(k*n<=b<=p*c and p<=n and (p==n)==(k>0),'watermark')
            for label,n in [('admitted',16),('decoded',10),('allocated',10),('buffered',48)]:
                empty,full,total=(s[label+t] for t in ('Empty','Full','Sum'))
                need(empty+full<=c and full*n<=total<=(c-empty)*n,'delivery')
    need(sum(int(x['retired']) for x in prior.values())==54836398,'work total')
    return by


def reduce_rows(entries):
    widths={s['width'] for s in entries}
    w,=widths
    def total(k):
        return sum(s[k] for s in entries)
    c=total('cycles')
    n=total('retired')
    q=total('commit0')
    return dict(images=len(entries),width=w,retired=n,clocks=c,ipc=n/c,
                gm=geometric_mean(s['retired']/s['cycles'] for s in entries),
                idle=q,emptySlots=q*w,partialSlots=(c-q)*w-n,full=total(f'commit{w}'),
                grants=total('grants'),opportunities=w*c,**{z:total(z) for z in ZERO})


def partition(by):
    names=sorted({k for k,w in by})
    em=[k for k in names if k not in ('coremark','dhrystone','fir')]
    need(len(em)==19,'suite')
    groups={'All 22':names,'Embench':em,'FIR':['fir'],'CoreMark':['coremark'],'Dhrystone':['dhrystone']}
    table={}
    for label,selection in groups.items():
        table[label]=[reduce_rows([by[k,w] for k in selection]) for w in [8,10]]
    return table


def panel(table):
    out=[r'\begin{tabular}{@{}lrrrrr@{}}\hline',
         r'Work & Retired & Clocks (8) & Clocks (10) & IPC (8) & IPC (10)\\ \hline']
    for label,(a,b) in table.items():
        out.append(f"{label} & {a['retired']:,} & {a['clocks']:,} & {b['clocks']:,} & "
                   f"{a['ipc']:.3f} & {b['ipc']:.3f}"+r'\\')
    return '\n'.join(out+[r'\hline\end{tabular}',''])


def compare(by):
    out=['program,retired,eight,ten,ipc8,ipc10,saved,ratio,tenIdle,tenActive,tenMeanActive,tenSlotLoss']
    for name,w in sorted(by):
        if w!=8:
            continue
        x,y=by[name,8],by[name,10]
        n,a,b,z=y['retired'],x['cycles'],y['cycles'],y['commit0']
        out.append(f'{name},{n},{a},{b},{n/a:.9f},{n/b:.9f},{a-b},{a/b:.9f},{z},{b-z},'
                   f'{n/(b-z):.9f},{10*b-n}')
    return '\n'.join(out)+'\n'


def control():
    with (HERE.parent/'relay/classics.csv').open() as f:
        return list(csv.DictReader(f))


def verify(write=False):
    if __package__:
        from .paths import verify as verify_paths
    else:
        from paths import verify as verify_paths
    verify_paths(write)
    if __package__:
        from .direction import verify as verify_direction
    else:
        from direction import verify as verify_direction
    verify_direction(write)
    if __package__:
        from .products import verify as verify_products
    else:
        from products import verify as verify_products
    verify_products(write)
    by=check(read(),control())
    table=partition(by)
    for name,text in [('panels.tex',panel(table)),('effects.csv',compare(by))]:
        path=HERE/name
        if write:
            path.write_text(text)
        need(path.read_text()==text,'stale '+name)
    print('Checked all 22 programs, both grant and retirement histograms, and 44 idle partitions.')
    if write:
        print(*table['All 22'],sep='\n')


if __name__=='__main__':
    verify('--write' in sys.argv)
