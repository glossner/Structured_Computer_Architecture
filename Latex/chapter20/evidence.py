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
    'Cache': ('hierarchy-2', None, 'fccd777af02b52c540caac32c057196ec56997b3'),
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
    row = dict(name=key, revision=sha, r2r_ps='', all_ps='', cells='', area_um2='',
               start='', end='', netlist_sha256='')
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
    db = json.loads((d/'registers.json').read_text())
    for kind, field in [('r2r','r2r_ps'),('overall','all_ps')]:
        text = (d/(kind+'.rpt')).read_text()
        slack = float(re.search(r'([-0-9.]+)\s+slack \(',text)[1])
        row[field] = f'{1000-slack:.4f}'
        if kind == 'r2r':
            row['start'] = db[re.search(r'Startpoint: (\S+)',text)[1]]
            row['end'] = db[re.search(r'Endpoint: (\S+)',text)[1]]
    text = (d/'map.log').read_text()
    row['cells'] = re.findall(r'Number of cells:\s+(\d+)',text)[-1]
    row['area_um2'] = re.findall(r"Chip area for module [^\n]+:\s+([\d.]+)",text)[-1]
    return row


def program(d, key, suffix, count, sha):
    log = d/(suffix+'.log')
    text = log.read_text()
    nums = {k:int(n) for k,n in re.findall(r'(\w+)=(\d+)',text)}
    check(nums['matched']==nums['retired']==count and nums['traps']==0 and
          nums['exit']==1 and nums.get('visible',1)==1, log)
    row = dict(name=key,program=d.name,elf_sha256=sha,retired=count,cycles=nums['cycles'])
    for field in 'active fast corrections paired maxRows maxControl wrap iqFull robFull lsqFull banks empty fills l2 contended stalls'.split():
        row[field] = nums.get(field,'')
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


def main():
    p = ArgumentParser()
    p.add_argument('root', type=Path)
    p.add_argument('--timing-only',action='store_true')
    p.add_argument('--designs',nargs='+',choices=DESIGNS,default=list(DESIGNS))
    a = p.parse_args()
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
