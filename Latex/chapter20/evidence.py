"""Collect complete local runs. No benchmark or netlist enters the book tree."""
from argparse import ArgumentParser
from pathlib import Path
import csv
import hashlib
import json
import re
import subprocess

HERE = Path(__file__).resolve().parent
DESIGNS = {
    'Control': ('ctl', 'mapped/hart', '0eeb6189cfb19bdd1b9b75f8fbc5edd342db0f0a'),
    'Cut': ('piped1', 'dual-mapped/piped', '582df2b3dd81f9c2f1c093acfeec628a9afb326c'),
    'Capture': ('ctl3', 'dual-mapped/flightctl', 'f3b8e129cc121784341186546d9a1036938cb9b1'),
    'W160': ('small', 'wide-mapped/small', '6e851e54b5b4065b51e68991e5988454fe81d273'),
    'W320': ('w2', 'wide-mapped/wide', '6e851e54b5b4065b51e68991e5988454fe81d273'),
    'W640': ('large', 'wide-mapped/large', '6e851e54b5b4065b51e68991e5988454fe81d273'),
    'Six': ('six1', 'dual-mapped/six', '582df2b3dd81f9c2f1c093acfeec628a9afb326c'),
    'Flight': ('flight-1', 'dual-mapped/flight', 'f3b8e129cc121784341186546d9a1036938cb9b1'),
    'Paired': ('paired-1', 'dual-mapped/paired', '07894bda39d853242c6631df0bb0b8dafb39e030'),
    'Split': ('split', 'dual-mapped/split', 'b568215567d2f9291fdd46c6d8b4bb1701822b89'),
    'Guarded': ('guard', 'dual-mapped/guarded', 'bbb7d561fb5ee3aee912112df6c1dee695219df7'),
    'Cache': ('hierarchy-2', None, 'fccd777af02b52c540caac32c057196ec56997b3'),
    'ReadPair': ('r2', None, 'c6e588b799e3e8bd6ed3a1efadb1f8d1115a52a2'),
}


# Standalone boundaries. Frequencies for these blocks are never used
# for a processor in compare.py. IntegerLane has a virtual I/O clock.
UNITS = {
    'IntegerLane': ('mapped/alu', DESIGNS['Control'][2]),
    'ProductLane': ('mapped/mul', DESIGNS['Control'][2]),
    'QuotientLane': ('mapped/div', DESIGNS['Control'][2]),
    'FloatingLane': ('mapped/fpu', DESIGNS['Control'][2]),
    'Sv39': ('mapped/mmu', DESIGNS['Control'][2]),
    'FmaPipe': ('dual-mapped/fma', DESIGNS['Six'][2]),
}


def save(name, rows):
    with (HERE/name).open('w', newline='') as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def check(condition, what):
    if not condition:
        raise ValueError(what)


def spike(ref):
    found = 0
    pattern = re.compile(rb' mem 0x0*80040000 0x0*1\s*$')
    with ref.open('rb') as f:
        for index, line in enumerate(f,1):
            if found:
                # Dhrystone writes the mailbox inside the measured function.
                # Spike can execute the 15-instruction epilogue before polling.
                tail_index = index - found - 1
                if ref.parent.name == 'dhrystone' and tail_index < 15:
                    pc = 0x80000850 + tail_index * 2
                    check(int(line.split()[3],16) == pc and not pattern.search(line), ref)
                else:
                    check(b'(0xa001)' in line or b'(0x0000006f)' in line, ref)
            elif pattern.search(line):
                found = index
    check(found, 'no completion in '+str(ref))
    return found


def mapped(root, key, rel, sha):
    row = dict(name=key, revision=sha, r2r_ps='', all_ps='', cells='', scope_info='', area_um2='',
               start='', end='', all_start='', all_end='', netlist_sha256='')
    if not rel:
        return row
    d = root/rel
    if not (d/'sta.log').exists():
        return row
    log = (d/'sta.log').read_text()
    if 'Analysis complete' not in log:
        return row
    check(' time 1ps' in log and ' capacitance 1fF' in log and '\nError' not in log, d)
    subprocess.run(['sha256sum','-c','netlist.sha256'],cwd=d,check=True)
    row['netlist_sha256'] = (d/'netlist.sha256').read_text().split()[0]
    comb = key == 'IntegerLane'
    db = {} if comb else json.loads((d/'registers.json').read_text())
    for kind, field in [('r2r','r2r_ps'),('overall','all_ps')]:
        if comb and kind == 'r2r':
            continue
        text = (d/(kind+'.rpt')).read_text()
        slack = float(re.search(r'([-0-9.]+)\s+slack \(',text)[1])
        row[field] = f'{1000-slack:.4f}'
        for name, label in [('start','Startpoint'),('end','Endpoint')]:
            pin = re.search(label+r': (\S+)',text)[1]
            if kind == 'r2r':
                row[name] = db[pin]
            else:
                row['all_'+name] = db.get(pin,pin)
    text = (d/'map.log').read_text()
    # Flattening retains descriptive $scopeinfo records in Yosys statistics.
    # Reconcile to the real Liberty instances in the generated netlist.
    counts = text.rsplit('Number of cells:',1)[1].split('Chip area for module',1)[0]
    total = int(counts.split()[0])
    row['scope_info'] = sum(map(int,re.findall(r'^\s*\$scopeinfo\s+(\d+)\s*$',counts,re.M)))
    row['cells'] = sum(map(int,re.findall(r'^\s*\w+_ASAP7_75t_R\s+(\d+)\s*$',counts,re.M)))
    check(total == row['cells']+row['scope_info'] and row['cells']>0,(d,total,row['cells']))
    row['area_um2'] = re.findall(r"Chip area for module [^\n]+:\s+([\d.]+)",text)[-1]
    return row


def program(d, key, suffix, count, sha):
    log = d/(suffix+'.log')
    text = log.read_text()
    nums = {k:int(n) for k,n in re.findall(r'(\w+)=(\d+)',text)}
    check(nums['matched']==nums['retired']==count and nums['traps']==0 and
          nums['exit']==1 and nums.get('visible',1)==1, log)
    row = dict(name=key,program=d.name,elf_sha256=sha,retired=count,cycles=nums['cycles'])
    for field in ('active fast corrections precise paired maxRows maxControl wrap iqFull robFull '
                  'lsqFull empty checked discard learned stale fills l2 contended stalls '
                  'loads stores hit forward mshr full secondaryHits icFills splitCycles').split():
        row[field] = nums.get(field,'')
    # On direct-memory systems banks counts conflicts. A cache harness can
    # print the fixed number of banks under the same key.
    cache = key in ('Cache','ReadPair')
    row['banks'] = '' if cache else nums.get('banks','')
    if cache:
        check(nums['visible']==1 and nums['loads']==nums['hit']+nums['forward'], log)
    if key=='Split':
        check(nums['stale'] <= min(nums['discard'],nums['learned']) and
              max(nums['discard'],nums['learned']) <= nums['checked'], log)
    for label in ['dispatch','issue','retire','floating','branch','multiply','load','store']:
        match = re.search('^'+label+' (.*)$',text,re.M)
        row[label+'_hist'] = ''
        if match:
            hist = [int(n) for n in match[1].split()]
            check(sum(hist) == nums['cycles'], log)
            if label=='retire':
                check(sum(n*k for k,n in enumerate(hist))==count,log)
            row[label+'_hist'] = ' '.join(map(str,hist))
    return row


def interfaces(root):
    with (HERE/'mapping.csv').open() as f:
        maps={r['name']:r for r in csv.DictReader(f)}
    rows=[]
    for key,(stem,rel,sha) in DESIGNS.items():
        if not rel:
            continue
        d=root/rel
        check((d/'netlist.sha256').read_text().split()[0]==maps[key]['netlist_sha256'],key)
        check('Analysis complete' in (d/'sta.log').read_text(),key)
        db=json.loads((d/'registers.json').read_text())
        for boundary in ('inputs','outputs','through'):
            report=(d/(boundary+'.rpt')).read_text()
            ps=1000-float(re.search(r'([-0-9.]+)\s+slack \(',report)[1])
            check(0<ps<=float(maps[key]['all_ps'])+0.001,(key,boundary))
            a,b=re.findall(r'(?:Startpoint|Endpoint): (\S+)',report)[:2]
            rows.append(dict(name=key,boundary=boundary,period_ps=f'{ps:.4f}',
                             launch=db.get(a,a),capture=db.get(b,b)))
    save('interfaces.csv',rows)


def main():
    p = ArgumentParser()
    p.add_argument('root', type=Path)
    p.add_argument('--timing-only',action='store_true')
    p.add_argument('--units-only',action='store_true')
    p.add_argument('--interfaces-only',action='store_true')
    p.add_argument('--designs',nargs='+',choices=DESIGNS,default=list(DESIGNS))
    a = p.parse_args()
    if a.interfaces_only:
        interfaces(a.root)
        return
    if a.units_only:
        rows = []
        for key, (rel, revision) in UNITS.items():
            row = mapped(a.root,key,rel,revision)
            check(row['all_ps'] and row['area_um2'], key)
            check((a.root/rel/'top').read_text().strip()==key, key)
            rows.append(row)
        save('units.csv',rows)
        return
    base = a.root/'experiments/workloads'
    if not a.timing_only:
        rows = []
        programs = sorted(f.parent for f in base.glob('*/code.elf'))
        check(len(programs)==22, 'require all 22 programs')
        for d in programs:
            sha = hashlib.sha256((d/'code.elf').read_bytes()).hexdigest()
            check(sha==(d/'elf.sha256').read_text().split()[0], d)
            count = spike(d/'ref')
            for key in a.designs:
                rows.append(program(d,key,DESIGNS[key][0],count,sha))
            print(d.name,count,flush=True)
        save('runs.csv',rows)
    save('mapping.csv',[mapped(a.root,key,*DESIGNS[key][1:]) for key in a.designs])


if __name__ == '__main__':
    main()
