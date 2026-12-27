"""Check page-table geometry, guest signatures, preserved fault metadata and mode controls."""
from pathlib import Path
import csv
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from confluence.report import check,table

# Bound to the three distinct ELF images in the source laboratory.
ELF={
    'alias':'7589e82351087869c17955fd8e6271724e32c707e562a57aab23c58f816e4dea',
    'fault':'cd1bdf386c52bc43a5c81f037515073fc8e79a2f1c4221dc30a7c22bee918d9d',
    'reject':'70ba6ebc7a550f556dc277b07d518467e112d5bd026064fc39df7af4bfb2dd5b',
}
EXPECTED={
    'alias':[('80000234','d','1000000000000'),('200000001008','d','100000000000')],
    'fault':[('800000000000','c','800000000000'),('80000120','f','8000000000')],
    'reject':[],
}


def read(k):
    with (ROOT/f'{k}.csv').open() as f:
        return list(csv.DictReader(f))


def walks(rows):
    data=table(rows,'top','mode','memory')
    check(len(data)==6,'walker coverage')
    for memory,old,new in [('direct',(200,598,2,5),(17,56,1,1)),
                           ('terrace',(202,604,4,5),(15,48,1,1))]:
        for top,mode,values in [('39','39',old),('48','39',old),('48','48',new)]:
            row=data[top,mode,memory]
            check(int(row['concurrent'])==4,'concurrent walks')
            check(tuple(int(row[k]) for k in ('walks','pteBeats','adWrites','l2Hits'))==values,
                  'walker counts')


def guests(rows,faults):
    by=table(rows,'case','wait')
    check(len(by)==6 and len(faults)==8,'guest coverage')
    for case,retired,clocks in [('alias',221,[3078,3747]),('fault',94,[849,1096]),('reject',26,[237,300])]:
        for wait,budget in zip(('0','5'),clocks):
            g=by[case,wait]
            check(g['elf']==ELF[case] and g['exit']=='1' and g['stopped']==g['hart']=='0','identity')
            check(g['compared']==('NA' if case=='reject' else str(retired)),'reference scope')
            check(int(g['retired'])==retired and int(g['cycles'])==budget,'guest clocks')
            events=[x for x in faults if (x['case'],x['wait'])==(case,wait)]
            check([(x['pc'],x['cause'],x['tval']) for x in events]==EXPECTED[case]
                  and len(events)==int(g['traps']),'precise trap')
            cycles=[int(x['cycle']) for x in events]
            check(all(x['hart']=='0' for x in events)
                  and all(a<b for a,b in zip([0]+cycles,cycles+[budget])),'fault order')
            if case=='fault' and wait=='0':
                check(cycles==[574,711],'worked trace')
    return by


def results(data):
    lines=[r'\begin{center}\small',r'\begin{tabular}{@{}lrrrl@{}}',r'\toprule',
           r'Guest & Retired & Wait 0 & Wait 5 & Check\\',r'\midrule']
    for k,label in [('alias','Remap and switch'),('fault','Fetch and store faults'),('reject','Reject mode 9')]:
        a,b=data[k,'0'],data[k,'5']
        test='CSR read-back' if k=='reject' else 'Spike'
        lines.append(f"{label} & {a['retired']} & {int(a['cycles']):,} & {int(b['cycles']):,} & {test}"+r'\\')
    return '\n'.join(lines+[r'\bottomrule',r'\end{tabular}',r'\end{center}',''])


def verify(write=False):
    walks(read('walks'))
    text=results(guests(read('trials'),read('faults')))
    dest=ROOT/'panels.tex'
    if write:
        dest.write_text(text)
    check(dest.read_text()==text,'stale fault table')
    print('Verified six walker controls, six precise guest runs and eight traps.')


if __name__=='__main__':
    verify('--write' in sys.argv)
