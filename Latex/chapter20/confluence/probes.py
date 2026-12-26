"""Collect only public counts from the simultaneous issue and cancellation tests."""
from argparse import ArgumentParser
from pathlib import Path
from collect import line,fields,save,require


def collect(runs):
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
