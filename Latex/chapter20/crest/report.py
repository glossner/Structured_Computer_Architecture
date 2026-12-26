"""Recompute the GU100 tables and check all three measured slot budgets."""
import argparse
import csv
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
WIDTH = {"paired":8, "crest4":4, "crest8":8}
LABEL = {"paired":"Paired", "crest4":"Crest4", "crest8":"Crest8"}
CASES = {
    "gzu": ("ab029e36e90c2812b3b1f469e66a67d22a56c276cd8944a1334987a0c8fdbdce",
            34373579,11905,34371243),
    "gzu-validation": ("930d912f9202715efd2cbd2ffcef7ec8f6b22c9006d4b13972b95f83b8e3eef9",
                       34367274,11978,34364941),
}


def check(test, name):
    if not test:
        raise ValueError(name)


def read(name):
    with (ROOT/(name+".csv")).open() as f:
        return list(csv.DictReader(f))


def table(data, *keys):
    out = {tuple(r[k] for k in keys):r for r in data}
    check(len(out)==len(data),"duplicate rows")
    return out


def vector(r,k):
    v = list(map(int,r[k].split()))
    check(min(v)>=0,"negative counter")
    return v


def hist(r,k):
    v = vector(r,k)
    check(sum(v)==int(r["cycles"]),k+" histogram")
    return sum(i*n for i,n in enumerate(v))


def ipc(r):
    return int(r["timed"])/int(r["clocks"])


def check_run(r,s):
    name,key = r["core"],r["key"]
    width = WIDTH[name]
    elf,events,begin,end = CASES[key]
    check(r["image"]==elf and int(r["retired"])==events and
          int(r["begin"])==begin and int(r["end"])==end and
          int(r["timed"])==end-begin,"reference or interval")
    check(int(r["last"])-int(r["first"])+1==int(r["clocks"])>0 and
          0<=int(r["first"])<=int(r["last"])<int(r["cycles"]),"retirement clocks")
    check(r["exit"]=="1" and r["traps"]==r["waits"]=="0","run contract")
    counts = {k:hist(r,k) for k in ("dispatch","issue","retire","floating","branch","multiply","load","store")}
    check(counts["retire"]==events and counts["floating"]==0, "instruction stream")
    for k in ("issue","dispatch","retire"):
        check(sum(vector(r,k)[width+1:])==0,k+" width")
    if name=="paired":
        check(s is None and int(r["iqFull"])>0, "control")
        return
    # An address match with an unsupported first instruction hands off
    # to the precise control without accepting a second packet.
    check(r["postHost"]=="0" and int(r["checked"])>=int(r["discard"])+int(r["paired"]),
          "second packet")
    check(int(r["maxRows"])<=16*width and int(r["maxControl"])>1,"window")
    check(int(s["granted"])==counts["issue"] and int(s["admitted"])==counts["dispatch"],
          "same edge counters")
    active = int(r["active"])
    for fields in ("empty operands limited granted","supply credits other admitted"):
        parts = [int(s[k]) for k in fields.split()]
        check(min(parts)>=0 and sum(parts)==width*active,fields)
    lost = vector(s,"retireLoss")
    check(len(lost)==9 and lost[:2]==[0,0] and sum(lost)+int(r["fast"])==width*active,
          "retirement budget")
    check(sum(vector(s,"loadRetired"))==active and 0<int(s["links"])<=counts["issue"]//2,
          "load coverage or link count")
    check(int(s["occupancy"])<=active*width*16 and int(s["ready"])<=int(s["waiting"]),
          "occupancy")


SPATIAL_IMAGES = {
    "1": "3a1a389a767aa1c2c658df69d6981faea820c053bde3be05ef2937cbcd03b1e2",
    "2": "89ac1d73f85a2537317e39f48200da0c5f93cd7733d9a990c93ae18ca1903acc",
}


def check_spatial(runs):
    by = table(runs,"harts","hart")
    check(set(by)=={("1","0"),("2","0"),("2","1")},"context coverage")
    _,events,begin,end = CASES["gzu"]
    for r in runs:
        check(r["image"]==SPATIAL_IMAGES[r["harts"]],"spatial application hash")
        check(int(r["body"])==events-6 and int(r["begin"])==begin and int(r["end"])==end and
              int(r["timed"])==end-begin and int(r["last"])-int(r["first"])+1==int(r["clocks"])>0,
              "application or timer")
        check(0<=int(r["first"])<=int(r["last"])<int(r["cycles"]) and
              int(r["peakLoads"])<=4 and int(r["peakStores"])<=2,"port cap")
        check(int(r["stores"])==int(r["backingWrites"])+int(r["pendingStores"]),"store acknowledgements")
        check((int(r["mixed"])>0)==(r["harts"]=="2") and
              0<=int(r["all8"])<=int(r["mixed"])<=int(r["cycles"]), "simultaneous issue")
        group = [u for u in runs if u["harts"]==r["harts"]]
        check(sum(int(u["timed"]) for u in group)==int(r["total"]) and
              max(int(u["last"]) for u in group)-min(int(u["first"]) for u in group)+1==int(r["makespan"]),
              "shared work")
        check(all(r[k]==u[k] for k in ("image","mixed","cycles","all8","contended","loads","stores","makespan","total") for u in group)
              and re.fullmatch("[0-9a-f]{64}",r["image"]), "configuration consistency")


def number(item):
    return f"{int(item):,}" if str(item).isdigit() else str(item)


def panel(name, lines):
    return "\\newcommand{\\"+name+"}{%\n"+"".join(
        " & ".join(map(number,row))+r" \\"+"\n" for row in lines)+"}\n"


def render(data,slots,shared):
    runs = table(data,"core","key")
    detail = table(slots,"core","key")
    check(len(runs)==6 and len(detail)==4, "coverage")
    check_spatial(shared)
    cycles, pressure, losses, budgets = [],[],[],[]
    for core,w in WIDTH.items():
        name = LABEL[core]
        p,v = (runs[core,key] for key in CASES)
        for key in CASES:
            check_run(runs[core,key],detail.get((core,key)))
        cycles.append([name,w,p["clocks"],f"{ipc(p):.4f}",v["clocks"],f"{ipc(v):.4f}",
                       f'{int(runs["paired","gzu"]["clocks"])/int(p["clocks"]):.3f}'])
        pressure.append([name,p["active"],p["corrections"],p["maxControl"],p["paired"],
                         p["robFull"],p["iqFull"],vector(p,"retire")[w]])
        if core=="paired":
            continue
        s = detail[core,"gzu"]
        for stage,keys in [("Rename","supply credits other admitted"),("Issue","empty operands limited granted")]:
            budgets.append([name,stage,*[s[k] for k in keys.split()],w*int(p["active"])])
        loss = vector(s,"retireLoss")
        losses.append([name,loss[2],loss[3],loss[4],loss[5],loss[6],loss[7],loss[8]])
    twin = [[r["harts"],r["hart"],r["clocks"],f"{ipc(r):.4f}",r["makespan"],
             f'{int(r["total"])/int(r["makespan"]):.4f}',r["mixed"]] for r in shared]
    spatial = table(shared, "harts", "hart")
    solo = spatial["1","0"]
    dual = spatial["2","0"]
    ratios = [[row[0], "1", row[3], row[-1]] for row in cycles]
    speed = 2*int(solo["clocks"])/int(dual["makespan"])
    aggregate = int(dual["total"])/int(dual["makespan"])
    contexts = [["Twin, serial", "2", f"{ipc(solo):.4f}", "1.000"],
                ["Twin, concurrent", "2", f"{aggregate:.4f}", f"{speed:.3f}"]]
    return (panel("CrestCycles",cycles)+panel("CrestPressure",pressure)+panel("CrestBudgets",budgets)
            +panel("CrestLoss",losses)+panel("CrestContexts",twin)
            +panel("CrestDirectRatio",ratios)+panel("CrestSharedRatio",contexts))


def timer(events):
    expected = [
        (281, "retire", "80000780", "00148493", "x9", 233),
        (283, "trap",   "80000784", "", "", 0),
        (288, "retire", "80001864", "34202373", "x6", (1<<63)+7),
        (301, "retire", "80001880", "34102373", "x6", 0x80000784),
        (307, "retire", "800018a4", "00043e03", "x28", 232),
        (311, "retire", "800018bc", "30200073", "x0", 0),
        (315, "retire", "80000784", "00943023", "x0", 0),
        (315, "retire", "80000788", "00148493", "x9", 234),
    ]
    check([(int(r["clock"]),r["event"],r["pc"],r["insn"],r["rd"],int(r["value"] or "0",16))
           for r in events]==expected, "interrupt prefix and restart")


def verify(write=False):
    timer(read("interrupt"))
    text = render(read("direct"),read("slots"),read("spatial"))
    file = ROOT/"panels.tex"
    if write:
        file.write_text(text)
    check(file.read_text()==text,"stale Crest tables")
    print("GU100: 6 single-hart streams, 4 packed slot budgets and 3 spatial applications")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    verify(p.parse_args().write)
