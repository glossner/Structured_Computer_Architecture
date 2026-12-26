"""Condense the public SummitNyte GU100 driver logs. Store counts, never the applications."""
import argparse
import csv
import hashlib
from pathlib import Path
import re

CORES = ("paired","crest4","crest8")
KEYS = ("gzu","gzu-validation")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data):
    if not data or any(r.keys()!=data[0].keys() for r in data):
        raise ValueError(path)
    with path.open("w") as f:
        writer = csv.DictWriter(f, fieldnames=data[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


def fields(line):
    return dict(re.findall(r"(\w+)=([0-9]+)\b",line))


def lines(text, name):
    values = [line for line in text.splitlines() if line.startswith(name)]
    if len(values)!=1:
        raise ValueError((name,values))
    return values[0]


def direct(path, c, key):
    log = (path/"rtl.log").read_text()
    roi = fields((path/"roi.txt").read_text())
    r = dict(core=c, key=key, image=digest(path/"code.elf"))
    for field in ("begin","end","timed","first","last","clocks"):
        r[field] = roi[field]
    header = fields(lines(log,"hart=0 "))
    if not (roi["records"]==header["retired"]==fields(lines(log,"matched="))["matched"]
            and header["exit"]=="1" and header["traps"]=="0"):
        raise ValueError("differential or exit failure")
    for field in ("retired","cycles","reads","writes","waits","traps","exit"):
        r[field] = header[field]
    for group in ("postHost=", "active=", "checked=", "paired="):
        r.update(fields(lines(log,group)))
    for group in ("dispatch","issue","retire","floating","branch","multiply","load","store"):
        values = lines(log,group+" ").split()[1:]
        r[group] = " ".join(values)
    if c=="paired":
        return r,None
    s = dict(core=c,key=key)
    for group in ("probes=", "issueSlots ", "renameSlots "):
        s.update(fields(lines(log,group)))
    for group in ("retireLoss", "loadRetired"):
        s[group] = lines(log,group+" ").split(" ",1)[1]
    return r,s


def spatial(path, n):
    log = (path/"rtl.log").read_text()
    roi = (path/"roi.txt").read_text().splitlines()
    stats = lines(log,"cycles=")
    aggregate = fields(roi[-1])
    counts = fields(stats)
    if not ("exit=1 visible=1" in stats and "traps=0,0 " in stats and
            len(roi)==n+1 and (n==1 or int(counts["mixed"])>0)):
        raise ValueError("incorrect rendezvous")
    for j,line in enumerate(roi[:-1]):
        values = fields(line)
        if int(values["hart"])!=j:
            raise ValueError("interleaved application order")
        r = dict(harts=n,image=digest(path/"both.elf"))
        for field in ("hart","body","begin","end","first","last","timed","clocks"):
            r[field] = values[field]
        r.update(makespan=aggregate["makespan"],total=aggregate["timed"])
        for field in ("cycles","mixed","all8","loads","stores","hit","fills","mshr","full",
                      "contended","stalls","peakLoads","peakStores"):
            r[field] = counts[field]
        r.update(fields(lines(log,"backingWrites=")), **fields(lines(log,"icFills=")))
        yield r


def timer_events(folder):
    """A short ordered, non-contiguous excerpt of the deterministic timer test."""
    trace = (folder/"wait0.txt").read_text().splitlines()
    log = (folder/"wait0.log").read_text()
    trap = re.findall(r"^trap cycle=(\d+) hart=0 pc=80000784 cause=8000000000000007 tval=0$",log,re.M)
    if len(trap)!=1:
        raise ValueError("asynchronous timer")
    events = []
    for line in trace:
        cycle, hart, mode, pc, insn, reg, value, _ = line.split()
        if int(pc,16) in (0x80000780,0x80001864,0x80001880,0x800018a4,
                           0x800018bc,0x80000784,0x80000788):
            events.append(dict(clock=cycle,event="retire",pc=pc[-8:],insn=insn,
                               rd=reg,value=value))
    events.insert(1,dict(clock=trap[0],event="trap",pc="80000784",insn="",rd="",value=""))
    return events


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--paired",type=Path,required=True)
    p.add_argument("--crest4",type=Path,required=True)
    p.add_argument("--crest8",type=Path,required=True)
    p.add_argument("--single",type=Path,required=True)
    p.add_argument("--dual",type=Path,required=True)
    args = p.parse_args()
    direct_runs = [direct(getattr(args,c)/k,c,k) for c in CORES for k in KEYS]
    shared = [*spatial(args.single,1),*spatial(args.dual,2)]
    args.out.mkdir(exist_ok=True,parents=True)
    save(args.out/"interrupt.csv",timer_events(args.crest8/"interrupt"))
    save(args.out/"direct.csv",[r for r,s in direct_runs])
    save(args.out/"slots.csv",[s for _,s in direct_runs if s])
    save(args.out/"spatial.csv",shared)
