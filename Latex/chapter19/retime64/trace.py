"""Recover every reported data arc by instance and pin from the actual mapped netlist."""
import argparse
import csv
import json
from pathlib import Path

def inspect(d, dest):
    lines=(d/"r2r.rpt").read_text().splitlines()
    endpoints=json.loads((d/"registers.json").read_text())
    ff0,ff1=lines[0].split()[1],lines[1].split()[1]
    nets=[]
    for line in lines:
        r=line.split()
        if len(r)==8 and r[0].isdigit() and r[5] in ('^','v'):
            inst,pin=r[6].split('/')
            nets.append(dict(step=len(nets),cell=inst,out_pin=pin,kind=r[7].strip("()"),
                delay_ps=r[3],arrival_ps=r[4],fanout=r[0]))
        if line.endswith('(net)'):
            nets[-1]['net']=r[0]
    names={r['cell'] for r in nets}|{ff1}
    instances={}
    with (d/"netlist.v").open() as f:
        for line in f:
            if not line.endswith(" (\n"):continue
            label=line.split()
            if len(label)!=3 or label[1] not in names:continue
            assert label[1] not in instances
            pins={}
            for pin in f:
                if pin.strip()==');':break
                key,value=pin.strip().lstrip('.').split('(',1)
                pins[key]=value.split(')')[0].strip()
            instances[label[1]]=(label[0],pins)
    assert len(instances)==len(names)
    assert nets[0]['cell']==ff0
    for i,evt in enumerate(nets):
        kind,pins=instances[evt['cell']]
        assert kind==evt['kind'] and pins[evt['out_pin']]==evt['net'], (evt, pins)
        nxt=nets[i+1]['cell'] if i+1<len(nets) else ff1
        sinks=[k for k,v in instances[nxt][1].items() if v==evt['net'] and k not in ('Y','QN','Q')]
        assert sinks and (nxt!=ff1 or sinks==['D']), (evt, instances[nxt])
        evt.update(sink=nxt, in_pin='/'.join(sinks))
    with dest.open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(nets[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(nets)
    print(d.name,endpoints[ff0],endpoints[ff1],len(nets)-1,'combinational arcs',nets[-1]['arrival_ps'],'ps')
    for row in nets:
        if not row['net'].startswith('_'):print(row)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('map',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    inspect(a.map,a.out)
