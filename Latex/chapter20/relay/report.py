"""Recalculate the load experiment from raw counts, preserving the original boundaries."""
from argparse import ArgumentParser
import csv
from decimal import Decimal as D
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from confluence import report as original
from confluence.report import check, table, rate, buckets, phases


def read(name):
    with (ROOT/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


def validate_guess(r):
    mode = int(r['policy'])
    keys = 'vp mr okV okR wrongV wrongR alias consumers discarded'.split()
    vp,mr,v,m,b,c,a,use,drop = (int(r[k]) for k in keys)
    check(mode in range(4) and min(vp,mr,v,m,b,c,a,use,drop)>=0, 'counter range')
    check((mode & 1 or vp==0) and (mode & 2 or mr==0), 'inactive policy')
    check(vp>=v+b and mr>=m+c and c>=a and vp+mr==v+m+b+c+drop, 'prediction balance')
    check(vp+mr or not use, 'use without offer')


def directed(rows):
    tests = dict(changing_load=(257,0), late_store_alias=(2070,0),
                 fault_suppression=(1032,48), broken_value=(456,0),
                 false_link=(406,0), trained_fault=(329,1))
    index = table(rows,'test','mode','wait','policy')
    check(len(index)==96, 'directed count')
    for name,(n,traps) in tests.items():
        ref = index[name,'direct','0','0']
        for memory in ['direct','terrace']:
            for wait in ('0','5'):
                for k in range(4):
                    r = index[name,memory,wait,str(k)]
                    check(len(r['elf'])==len(r['stream'])==64 and r['elf']==ref['elf']
                          and r['stream']==ref['stream'], 'program or architectural stream')
                    check(int(r['traps'])==traps and int(r['retired'])==n, 'trap or retirement count')
                    validate_guess(r)
                    if name=='false_link' and k&2:
                        check(min(int(r[q]) for q in ('okR','wrongR','alias','consumers'))>0,'wrong name')
                    if name=='broken_value' and k&1:
                        check(min(int(r[q]) for q in ('okV','wrongV','consumers'))>0,'wrong value')
                    if name=='trained_fault' and k&1:
                        check(min(int(r[q]) for q in ('okV','discarded','consumers'))>0,'trained fault')
    return index


def verify_rates(rows):
    expected = table(original.read('../rates-flight'), 'operation')
    actual = table(rows,'operation')
    check(len(actual) == 32 and expected.keys() == actual.keys(), 'operation inventory')
    for (op,),r in actual.items():
        group = int(r['ops_per_group'])
        check(int(r['full_groups']) == 64, 'incomplete group')
        if not op.startswith('mul'):
            check(all(r[k]==expected[op,][k] for k in ('elf_sha256','matched')), 'rate images')
        first = op.split('.')[0]
        gap = 1
        if first.startswith(('div','rem')):
            gap = 33 if first.endswith('w') else 65
        if first in ('fdiv','fsqrt'):
            gap = 33 if op.endswith('.s') else 62
        size = 8 if op=='add' else (4 if op.startswith('mul') else
               (6 if gap==1 else (1 if op.startswith('f') else 2)))
        check(group==size and int(r['independent_span'])==63*gap+1, 'packet size or spacing')
        check(abs(D(r['independent_rate'])-D(size)/gap)<D('0.0000000051'), 'rate')
        chain = ('32x0 31x1' if op=='add' else
                 '63x'+str(gap if gap>1 else (5 if first.startswith('mul') else 8)))
        check(r['chain_gaps']==chain and r['group_gaps']=='63x'+str(gap),'chain spacing')
    return actual


def programs(rows):
    expected = {r['program']:r for r in original.read('../runs') if r['name']=='Control'}
    data = table(rows,'program','policy')
    check(len(data)==46 and len(expected)==22, 'whole programs')
    for name,ref in expected.items():
        for policy in ('0123' if name=='fir' else '03'):
            r = data[name,policy]
            check(r['elf']==ref['elf_sha256'] and r['retired']==ref['retired'], 'whole-program identity')
            check(r['mode']=='terrace' and r['traps']=='0' and int(r['cycles'])>0, 'cold bare execution')
            validate_guess(r)
    return data


def validate(groups, threads, demand):
    old = original.validate(*(original.read(k) for k in ('groups','threads','demand')))
    keys = ('policy','case','harts')
    runs = table(groups,*keys)
    harts = table(threads,*keys,'hart')
    req = table(demand,*keys,'h','kind')
    expected = {('0','gzu','1')}
    expected.update((p,c,'1') for c in original.CASES for p in '123')
    expected.update(('3',c,'2') for c in original.CASES)
    check(set(runs)==expected and len(harts)==11 and len(req)==33,'GU matrix')
    for key,g in runs.items():
        policy,case,count = key
        n = int(count)
        seed = ('cached',case,count)
        ref = old[0][seed]
        check(all(g[k]==ref[k] for k in ('mode','source','image','timed')), 'changed GU input')
        c = int(g['cycles'])
        check(n==2 or not int(g['mixed']), 'unexpected peer')
        check(0<=int(g['all8'])<=c and 0<=int(g['mixed'])<=c,'utilization')
        issue,ret = ([int(x) for x in g[k].split(',')] for k in ['issue','retired'])
        check(len(issue)==len(ret)==2 and not any(issue[n:]+ret[n:]),'hart counts')
        check(buckets(g['issueTotal'],c,sum(issue))[8]==int(g['all8']), 'all slots')
        buckets(g['commitTotal'],c,sum(ret))
        spans = []
        lookups = []
        for i in range(n):
            member = key + (str(i),)
            row = harts[member]
            original_hart = old[1][seed+(str(i),)]
            check(all(row[k]==original_hart[k] for k in ('mode','timed','body','begin','end')),'Spike interval')
            first,last = int(row['first']),int(row['last'])
            check(0<=first<=last<c and last-first+1==int(row['clocks']), 'timer')
            rate(row,last-first+1)
            spans.append((first,last))
            issued = buckets(row['issueHist'],c,issue[i])
            retired = buckets(row['retireHist'],c,ret[i])
            buckets(row['noCommitHist'],retired[0])
            check(0<=int(row['rows'])<=128*c and int(row['maxGap'])<c,'window')
            above = int(row['mixedAbove4'])
            check(0<=above<=min(int(g['mixed']),sum(issued[5:])) and (n==2)==(above>0),'shared slots')
            validate_guess(row)
            check(int(row['consumers'])<=issue[i], 'consumer grants')
            lookups.extend(req[member+(k,)] for k in ['early','check','store'])
            if policy=='0':
                check(all(row[k]==v for k,v in original_hart.items()), 'control counters')
        span = max(b for a,b in spans)-min(a for a,b in spans)+1
        check(span==int(g['makespan']), 'timer union')
        rate(g,span)
        phases(lookups,g)
        if policy=='0':
            check(all(g[k]==v for k,v in ref.items()), 'control reproduction')
    return runs,harts,old


def compare(raw):
    runs, threads, prior = raw
    for image in original.CASES:
        for h in ('1','2'):
            base = prior[0]['cached', image, h]
            for mask in ('0123' if h == '1' else '03'):
                k = mask,image,h
                g = runs[k] if mask != '0' else base
                cohort = [threads[k+(str(i),)] for i in range(int(h))] if mask!='0' else []
                def total(key):
                    return sum(int(r[key]) for r in cohort)
                cost = int(g['makespan'])
                ratio = D(base['makespan']) / cost
                rate_now = D(g['timed']) / cost
                rate_before = D(base['timed']) / D(base['makespan'])
                solo = (runs[mask,image,'1'] if mask!='0' else prior[0]['cached',image,'1'])
                clocks = ([D(r['clocks']) for r in cohort] if cohort else
                          [D(prior[1]['cached',image,h,str(i)]['clocks']) for i in range(int(h))])
                yield dict(policy=mask, case=image, harts=h, timed=g['timed'],
                           span=cost, ipc=g['ipc'], delta=f'{rate_now-rate_before:+.9f}',
                           percent=f'{(ratio-1)*100:+.5f}', saved=int(base['makespan'])-cost,
                           normalized=f'{int(h)*D(solo["makespan"])/cost:.9f}',
                           fairness=f'{min(clocks)/max(clocks):.9f}',
                           value=total('vp'), name=total('mr'), validated=total('okV')+total('okR'),
                           wrong=total('wrongV')+total('wrongR'), alias=total('alias'),
                           discarded=total('discarded'), uses=total('consumers'))


def paired(data):
    names = sorted({key[0] for key in data})
    check(len(names) == 22 and {'fir','coremark','dhrystone'} <= set(names), 'inventory')
    emb = sorted(set(names) - {'fir','dhrystone','coremark'})
    for name,keys in ([(n,[n]) for n in names]+[('Embench',emb), ('All',names)]):
        def total(key,mask):
            return sum(int(data[n,mask][key]) for n in keys)
        n = total('retired','0')
        before,after = (total('cycles',m) for m in '03')
        check(n==total('retired','3'), 'whole retirements')
        yield dict(program=name, images=len(keys), retired=n, control=before, both=after,
                   ipc0=f'{D(n)/before:.9f}', ipc3=f'{D(n)/after:.9f}',
                   saved=before-after, percent=f'{(D(before)/after-1)*100:+.5f}',
                   vp=total('vp','3'), mr=total('mr','3'),
                   wrong=total('wrongV','3')+total('wrongR','3'),
                   discarded=total('discarded','3'), uses=total('consumers','3'))


def check_panels(raw, suites, write=False):
    from confluence.collect import save
    gu = list(compare(raw))
    whole = list(paired(suites))
    lines = ['% Generated by chapter20/relay/report.py.']
    names = ['Control','Value','Name','Both']
    body,counters,work = [],[],[]
    for r in gu:
        k = int(r['policy'])
        label = ('P' if r['case']=='gzu' else 'V')+r['harts']
        name = names[k]
        body.append([label, name, f'{r["span"]:,}', f'{D(r["ipc"]):.6f}',
                     f'{D(r["percent"]):+.3f}' if k else '---'])
        if k:
            counters.append([label, name]+[f'{r[j]:,}' for j in
                            ('value','name','wrong','discarded','uses')])
    for r in whole:
        if r['program'] in ('fir','dhrystone','coremark','Embench','All'):
            title = {'fir':'FIR','dhrystone':'Dhrystone','coremark':'CoreMark'}.get(
                r['program'],r['program'])
            work.append([title]+[f'{r[k]:,}' for k in ('retired','control','both','saved')])
    details = [[r['program']]+[f'{r[k]:,}' for k in ('control','both','wrong','uses')]
               for r in whole if r['images']==1 and r['program'] not in ('fir','dhrystone','coremark')]
    check(len(details)==19,'Embench panel membership')
    for label,rows in [('Rates',body), ('Offers',counters), ('Programs',work), ('Embench',details)]:
        lines.append(r'\newcommand{\relay'+label+'}{%')
        lines.extend(' & '.join(row)+r'\\' for row in rows)
        lines.append('}')
    text = '\n'.join(lines)+'\n'
    panels = ROOT/'panels.tex'
    if write:
        panels.write_text(text)
    check(panels.read_text()==text, 'outdated LaTeX')
    for key,rows in [('comparison',gu), ('programs',whole)]:
        if write:
            save(ROOT,key,rows)
        check(read(key)==[{k:str(v) for k,v in r.items()} for r in rows], 'outdated '+key)
    print('9 new GU runs, 11 Spike streams, 33 access groups and 46 whole programs verified')


def precise(rows):
    witness, = rows
    check(witness==dict(training='32', last_ok='1121', fault_pc='8000003c', replay='1184',
                        sentinel_at='1185', old_value='0x721', trap='1188', cause='5',
                        address='80010000', handler='1193', store_value='31'),
          'fault example differs from the measured trace')


def verify(write=False, probes=False):
    precise(read('fault'))
    d = directed(read('directed'))
    rates = verify_rates(read('rates'))
    print(len(d),'directed tests and',len(rates),'arithmetic probes verified')
    if probes:
        return
    raw = validate(read('groups'), read('threads'), read('demand'))
    suites = programs(read('classics'))
    check_panels(raw, suites, write)


def main():
    p = ArgumentParser()
    p.add_argument('--probes', action='store_true')
    p.add_argument('--write', action='store_true')
    a = p.parse_args()
    verify(a.write,a.probes)


if __name__=='__main__':
    main()
