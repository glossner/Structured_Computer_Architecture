"""Join architectural cohorts by useful work. Never transfer IPC between images."""
from decimal import Decimal as D
import re

from weighting_tables import rows, macro, require

PATH = "deepfp/"
ACTIVE = ("cubic", "minver", "nbody", "st", "wikisort")
OPTS = ("o1", "o3")
Z = "rv32i_zmmul"
GROUPS = "sf df sf_df tf imul idiv clz libm other".split()


def read():
    data = {key: rows(PATH+key+".csv") for key in ("soft","hardware","ports","integer","timing")}
    data["control"] = rows("products/flow/flow.csv")
    data["maps"] = rows("products/flow/timing.csv")
    data["integer_runs"] = rows("coremark/observed.csv")
    data["i"] = rows("ilp/observations.csv")
    return data


def unique(items):
    result = {(r["program"],r["build"],r["isa"]):r for r in items}
    require(len(result)==len(items),"Duplicate program/build/ISA")
    return result


def check(data):
    core = {r["key"]:r for r in data["integer_runs"]}
    require(len(data["integer"]) == len(core) == 10, "CoreMark regions")
    for r in data["integer"]:
        old = core[r["key"]]
        require(r["image"] == old["image"] and r["retired"] == old["retired"] and
                int(r["imul"]) == int(old["mulWords"]) and r["fp"] == r["arch_fp"] == "0",r["key"])
    base = {(r["name"],r["opt"]):r for r in data["control"] if r["opt"] in OPTS}
    plain = {(r["program"],r["build"]):r for r in data["i"] if r["build"] in OPTS}
    soft = unique(data["soft"])
    require(len(base)==44 and len(soft)==88, "Source cohorts")
    for (name,opt),control in base.items():
        for isa in ("rv32i",Z):
            r = soft[name,opt,isa]
            require(sum(int(r[k]) for k in GROUPS)==int(r["retired"]), (name,isa))
            require(bool(sum(int(r[k]) for k in GROUPS[:4]))==(name in ACTIVE), (name,opt))
            if isa==Z or name!="fir":
                ref = control if isa==Z else plain[name,opt]
                require(r["retired"]==ref["retired"] and
                        r["image_sha256"]==ref.get("sha256",ref.get("image_sha256")),name)
    ports = unique(data["ports"])
    require(len(ports)==20 and {n for n,_,_ in ports}=={"FIXED","LPC","LZ4","WEBP","SOR"},"ports")
    for (name,opt,isa),r in ports.items():
        require((int(r["df"])>0)==(name=="SOR") and opt in OPTS and isa in ("rv32i",Z),name)
        require(r["core"] == ("Flow32" if isa==Z else "Tag"),"region core")
    hard = {(r["program"],r["build"]):r for r in data["hardware"]}
    require(len(data["hardware"])==len(hard)==12, "Expected six pairs")
    for (name,opt),r in hard.items():
        require(r["isa"]=="rv32ifd_zicsr_zmmul" and int(r["d_compute"])>0,(name,opt))
        require(sum(int(r[k]) for k in GROUPS)==int(r["retired"]),name)
        require(not any(int(r[k]) for k in GROUPS[:3]) and
                bool(int(r["tf"]))==(name=="cubic"), "Residual software FP")
        require(all(re.fullmatch("[0-9a-f]{64}",r[k]) for k in ("sha256","trace_sha256")),name)
        require(bool(r["roi_cycles"])==(name=="sor"),"ROI scope")
    tt = {r["name"]:r for r in data["timing"]}
    old = next(r for r in data["maps"] if r["name"]=="mulflow")
    require(all(old[k]==v for k,v in tt["mulflow"].items()),"Flow32 mapping")
    for t in tt.values():
        require(D(t["overall"])>=D(t["r2r"])>0 and D(t["um2"])>0,"Invalid mapped clock")
    return base, soft, ports, hard, tt


def render(data, csv_text):
    base, soft, ports, hard, tt = check(data)
    detail, totals, cases, profile, region = [], [], [], [], []
    for name in ACTIVE:
        r = soft[name,"o1",Z]
        profile.append([name]+[f"{int(r[k]):,}" for k in ("sf","df","sf_df","tf","imul","idiv")])
    for opt in OPTS:
        for name in (*ACTIVE,"sor"):
            roi = name=="sor"
            a = ports["SOR",opt,Z] if roi else base[name,opt]
            b = hard[name,opt]
            r = "roi_" if roi else ""
            na,ca,nb,cb = [int(x) for x in [a["retired"],a["cycles"],b[r+"retired"],b[r+"cycles"]]]
            old = a["image" if roi else "sha256"]
            require(old!=b["sha256"] and min(na,ca,nb,cb)>0 and ca*4>=na and cb*4>=nb, name)
            ta,tb = D(ca)*D(tt["mulflow"]["r2r"])/D(10**9),D(cb)*D(tt["fp1"]["r2r"])/D(10**9)
            for cpu,n,c,image,trace,t in (
                ("mulflow",na,ca,old,a["roi_trace" if roi else "trace_sha256"],ta),
                ("fp1",nb,cb,b["sha256"],b["roi_trace" if roi else "trace_sha256"],tb)):
                detail.append(dict(program=name,build=opt,core=cpu,scope="kernel" if roi else "program",
                                   retired=n,cycles=c,ipc=f"{D(n)/c:.8f}",r2r_ps=tt[cpu]["r2r"],
                                   estimated_ms=str(t),all_ms=str(D(c)*D(tt[cpu]["overall"])/D(10**9)),
                                   relative_to_soft=f"{t/ta:.8f}",speedup=f"{ta/t:.8f}",image=image,trace=trace))
            if roi:
                region.append([opt.upper(),f"{na:,}",f"{ca:,}",f"{nb:,}",f"{cb:,}",
                               f"{ta*1000:,.1f}",f"{tb*1000:,.1f}",f"{ta/tb:.2f}"])
            else:
                cases.append([name,opt.upper(),f"{na:,}",f"{ca:,}",f"{nb:,}",f"{cb:,}",
                              f"{D(na)/ca:.3f}",f"{D(nb)/cb:.3f}",f"{ta:.2f}",f"{tb:.2f}"])
        for cpu,title in [("mulflow","Flow32"),("fp1","DeepNyteFp")]:
            group = [d for d in detail if d["scope"]=="program" and d["build"]==opt and d["core"]==cpu]
            n,c = [sum(d[k] for d in group) for k in ["retired","cycles"]]
            t = sum(D(d["estimated_ms"]) for d in group)
            if cpu=="mulflow":
                control=t
            totals.append([title,opt.upper(),f"{n:,}",f"{c:,}",f"{D(n)/c:.3f}",
                           *(f"{D(10**6)/D(tt[cpu][k]):,.1f}" for k in ["r2r","overall"]),
                           f"{t:.2f}",f"{t/control:.3f}",f"{control/t:.3f}"])
    return {PATH+"panels.tex":macro("FPHelperRows",profile)+macro("FPTimeRows",cases)+
            macro("FPRegionRows",region)+macro("FPTotalRows",totals),PATH+"times.csv":csv_text(detail)}
