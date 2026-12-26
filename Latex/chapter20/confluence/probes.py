"""Collect only public counts from the simultaneous issue and cancellation tests."""
from argparse import ArgumentParser
from pathlib import Path
from collect import line,fields,save,require


def race(path):
    """Verify the peer-write timeline against both observations and retirements."""
    require((path/'pass.rc').read_text().strip()=='0',path)
    log = (path/'new-0-0.log').read_text().splitlines()
    require('early h0 cycle=15 addr=800001c0 value=0' in log, 'early load')
    require(fields(line('\n'.join(log),'hart=0 '))['replay']=='1', 'peer replay')
    trace = [x.split() for x in (path/'new-0-0.trace').read_text().splitlines()]
    for tick, hart, insn, rd, value in [
            (54,1,'001f0f13','x30',136), (55,1,'01e43023','x0',0),
            (80,0,'0324c9b3','x19',4115), (145,0,'0329c9b3','x19',1371),
            (148,0,'00043383','x7',136), (152,0,'00138e13','x28',137),
            (153,0,'01c43423','x0',0)]:
        require(sum(int(a[0])==tick and int(a[1])==hart and a[4]==insn
                    and a[5]==rd and int(a[6],16)==value for a in trace)==1, tick)


def collect(runs):
    race(runs/'races')
    tests = [('burst1','burst'),('burst2','burst'),('lend0','lend'),
             ('lend1','lend'),('mixed','mixed'),('cancel','cancel')]
    for test, folder in tests:
        for mode in ('direct','terrace'):
            if folder=='lend' and mode=='terrace':
                continue
            path = runs / folder
            require((path/'pass.rc').read_text().strip()=='0',path)
            s = (path/f'{test}-{mode}.log').read_text()
            total = fields(line(s,'shared mode='))
            require(total['mode']==mode and total['exit']==total['visible']=='1',test)
            row = dict(test=test,mode=mode)
            for k in ('cycles','traps','mixed','all8','fpMixed','fpFull'):
                row[k] = total[k]
            row['commit8'] = line(s,'commitTotal ').split()[-1]
            for h in range(2):
                active = h==0 or test!='burst1'
                for event in ('issue','retire'):
                    row[f'{event}8_{h}'] = line(s,event+str(h)+' ').split()[-1] if active else ''
                for k in ('mixedAbove4','redirects','maxGap'):
                    row[f'{k}_{h}'] = fields(line(s,f'hart={h} '))[k] if active else ''
            yield row


if __name__ == '__main__':
    p = ArgumentParser()
    p.add_argument('runs',type=Path)
    p.add_argument('out',type=Path)
    a = p.parse_args()
    save(a.out,'probes',list(collect(a.runs)))
