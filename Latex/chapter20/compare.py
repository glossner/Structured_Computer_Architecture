"""Derive the end-of-chapter summary from checked, equal-work cohorts."""
from pathlib import Path
import csv
from math import exp, log
from statistics import mean

base = Path(__file__).resolve().parent


def read(name):
    with (base/name).open() as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (base/name).open('w', newline='') as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def check(value, label):
    if not value:
        raise SystemExit(f'bad cohort or result for {label}')


def total(row, key):
    return sum(int(r[key]) for r in row.values())


configs = {'Control':'1 / serial', 'Cut':'1 / FP7','Capture':'1 / staged', 'W160':'8 / 160', 'W320':'8 / 320',
           'W640':'8 / 640', 'Six':'8 / 320 FP7', 'Flight':'8 / 320 staged','Paired':'8 / 320 pair',
           'Split':'8 / 320 split', 'Guarded':'8 / 320 PMP', 'Cache':'8 / 320 L1+L2', 'ReadPair':'8 / 320 2R'}
runs = read('runs.csv')
maps = read('mapping.csv')
check([m['name'] for m in maps]==list(configs),'configuration order')
check(len(runs)==22*len(configs),'number of runs')
control = {r['program']:r for r in runs if r['name']=='Control'}
check(len(control)==22 and total(control,'retired')==54836398,'control')
baseline = float(next(r['r2r_ps'] for r in maps if r['name']=='Control'))
summary, table, times = [], [], []
for m in maps:
    key = m['name']
    design = [r for r in runs if r['name']==key]
    by_name = {r['program']:r for r in design}
    check(len(design)==22 and by_name.keys()==control.keys(), key)
    period = float(m['r2r_ps'] or 0)
    overall = float(m['all_ps'] or 0)
    check((period and overall >= period) or (not period and not overall), key)
    cycles = total(by_name,'cycles')
    inst = total(by_name,'retired')
    ipc = inst/cycles
    for name,r in by_name.items():
        first = control[name]
        check(all(first[k]==r[k] for k in ['elf_sha256','retired']), key + name)
        c = int(r['cycles'])
        times.append(dict(name=key,program=name,cycles=c,retired=r['retired'],
                          ipc=f"{int(r['retired'])/c:.8f}",
                          mapped_us=f'{period*c/1e6:.8f}' if period else '',
                          all_mapped_us=f'{overall*c/1e6:.8f}' if overall else '',
                          vs_control=f"{baseline*int(first['cycles'])/(period*c):.8f}" if period else ''))
    speed = baseline * total(control,'cycles')/(period*cycles) if period else None
    gm = exp(mean(log(int(r['retired'])/int(r['cycles'])) for r in design))
    summary.append(dict(name=key,retired=inst,cycles=cycles,ipc=f'{ipc:.8f}',gm_ipc=f'{gm:.8f}',
                        period_ps=m['r2r_ps'],all_ps=m['all_ps'],area_um2=m['area_um2'],
                        r2r_mhz=f'{1e6/period:.8f}' if period else '',
                        all_mhz=f'{1e6/overall:.8f}' if overall else '',
                        all_mapped_ms=f'{overall*cycles/1e9:.8f}' if overall else '',
                        mapped_ms=f'{period*cycles/1e9:.8f}' if period else '',
                        vs_control=f'{speed:.8f}' if period else ''))
    clock = f'{1e6/period:.2f}' if period else '--'
    ms = f'{period*cycles/1e9:,.2f}' if period else '--'
    ratio = f'{speed:.3f}' if period else '--'
    ps = f'{period:,.1f}' if period else '--'
    area = f"{float(m['area_um2']):,.0f}" if period else '--'
    table.append(f"{key} & {configs[key]} & {cycles:,} & {ipc:.4f} & {ps} & {clock} & {area} & {ms} & {ratio} " + r"\\")
save('times.csv', times)
save('summary.csv', summary)
(base/'summary.tex').write_text('\n'.join(table)+'\n\\bottomrule\n')
print('\n'.join(table))
