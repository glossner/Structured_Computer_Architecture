"""Reconcile the three fixed-width slot budgets and the correct-path sensitivity study."""
from decimal import Decimal as D
import re

from lsu_tables import index
from packed64_tables import histogram, same
from supply64.collect import CASES, PARENT, TRIALS, features
from weighting_tables import macro, require, rows

CORES = [PARENT,*TRIALS]
GROUPS = (
    "dispatch frontSupply frontRob frontSq frontCut",
    "grants emptyIssue waitIssue portIssue undoIssue flushIssue",
    "retired overhang retireEmpty retireCut retirePending retireMemory retireAlu retireLoad retireMul"
)


def read():
    data = {name:rows("supply64/"+name+".csv") for name in
            ("observed","manifest","rtl","products","integer","fir","memory","probes",
             "ports","sensitivity","repeat")}
    repeat = index(data["repeat"],"key")
    for category in ("observed","products","integer","fir"):
        for r in rows("packed64/"+category+".csv"):
            if r["core"] != PARENT:
                continue
            if category == "observed":
                fields = repeat[r["key"],]
                same(r,fields," ".join(set(fields)&set(r)))
                r.update(fields)
            data[category].append(r)
    return data


def check(d):
    runs = index(d["observed"],"core","key")
    manifest = index(d["manifest"],"core")
    rtl = index(d["rtl"],"core")
    products = index(d["products"],"core","name")
    filters = index(d["fir"],"core","opt")
    integer = index(d["integer"],"core","kind","count")
    ports = index(d["ports"],"core","opt")
    memory = index(d["memory"],"core","wait","region")
    probes = index(d["probes"],"core","test","wait","region")
    require(len(runs)==6 and len(products)==18 and len(filters)==6 and len(integer)==9,"scope")
    for c in CORES:
        for key in CASES:
            r = runs[c,key]
            same(r,runs[PARENT,key],"image trace begin end retired loads stores controls conditional products whole_retired")
            clocks = int(r["cycles"])
            require(0 < clocks == int(r["last"])-int(r["first"])+1 <= int(r["total"])
                    and int(r["end"])-int(r["begin"])==int(r["retired"]), "timer")
            for group in GROUPS:
                parts = [int(r[k]) for k in group.split()]
                require(min(parts)>=0 and sum(parts)==4*clocks,"unbalanced "+group)
            histogram(r,"retire",clocks,int(r["retired"]))
            histogram(r,"issue",clocks,int(r["grants"]))
            histogram(r,"dispatch",clocks,int(r["dispatch"]))
            histogram(r,"ready",clocks,int(r["issuePossible"]))
            require(sum(int(r[k]) for k in ("misConditional","misDirect","misIndirect"))==int(r["redirects"]),
                    "control classes")
            require((int(r["secondWords"])>0)==(c!=PARENT) and
                    int(r["secondBlock"])<=int(r["secondWords"])<=4*int(r["secondBlock"]) and
                    (int(r["fastLinks"])>0)==(c=="knot64"),"enabled features")
        if c == PARENT:
            continue
        m = manifest[c,]
        require(all(m[k]==str(v) for k,v in features(c).items()) and
                m["gate"]==m["revision"] and re.fullmatch("[0-9a-f]{40}",m["revision"]) and
                re.fullmatch("[0-9a-f]{64}",rtl[c,]["manifest"]), "frozen RTL")
        for _,name in [k for k in products if k[0]==PARENT]:
            r = products[c,name]
            same(r,products[PARENT,name],"image_sha256 trace_sha256 products kernel_retired program_retired checked_outputs")
            histogram(r,"retire",int(r["retirement_span"]),int(r["kernel_retired"]))
            if name in ("mul","halves"):
                require(int(r["grant4"])==int(r["grant_span"])==1024,"products")
            if name.startswith("fir-"):
                require(int(r["retirement_span"])<=1796 and r["checked_outputs"]=="1024","FIR gate")
        for _,kind,size in [k for k in integer if k[0]==PARENT]:
            r = integer[c,kind,size]
            same(r,integer[PARENT,kind,size],"image_sha256 trace_sha256 retired")
            if kind=="independent":
                require(4*int(r["longest4"])==int(size),"integer throughput")
        for opt in ("o1","o3"):
            r = filters[c,opt]
            same(r,filters[PARENT,opt],"image trace kernel_retired kernel_mul kernel_branches whole_retired")
            require(int(r["verified_outputs"])==1024 and int(r["kernel_mul"])==4096 and
                    int(r["kernel_end"])-int(r["kernel_start_exclusive"])==int(r["kernel_cycles"]) and
                    ports[c,opt]["clocks"]==r["kernel_cycles"],"compiled FIR")
        for w in ("0","6","19"):
            for region in ("independent_loads","dependent_loads","load_use","independent_alu"):
                r = memory[c,w,region]
                require(int(r["instructions"])==(256 if region=="load_use" else 128),"wait sweep")
            for test in ("isolated","cumulative"):
                r = probes[c,test,w,"integer"]
                require(int(r["grant_span"])==(64 if c=="knot64" else 128),"dependency chain")
                for region in ("even","striped","cluster"):
                    r = probes[c,test,w,region]
                    require(sum(int(r[k]) for k in ("accepted","denied","excess"))==128,"load grants")
            require(memory[c,"0","load_use"]["gaps"]=="1x128","load use")
    plan = index(d["sensitivity"],"key","window","sq","blocks","links","issue","intake","retire","ports")
    require(len(plan)==60,"sensitivity sweep")
    for r in plan.values():
        require(r["retired"]==runs[PARENT,r["key"]]["retired"] and
                abs(D(r["retired"])/D(r["clocks"])-D(r["ipc"]))<D(".000006") and
                int(r["retired"])<=int(r["clocks"])*int(r["retire"]), "trace bounds")


def render(d, csv_text):
    check(d)
    runs = index(d["observed"],"core","key")
    fir = index(d["fir"],"core","opt")
    products = index(d["products"],"core","name")
    summary, slots, packets = [],[],[]
    for c in CORES:
        label = c.capitalize()
        row = [label]
        for k in CASES:
            r = runs[c,k]
            row += [r["cycles"], f'{int(r["retired"])/int(r["cycles"]):.4f}']
        summary.append(row+[products[c,k]["retirement_span"] for k in ("fir-taps","fir-sliding")]
                       +[fir[c,k]["kernel_cycles"] for k in ("o1","o3")])
        r = runs[c,"gzu"]
        slots.append([label]+[f'{int(r[k])/1e6:.3f}' for k in GROUPS[1].split()])
        packets.append([label]+[r[k] for k in ("secondBlock","secondWords","wrongSecond","bothTaken",
                                               "fastLinks","redirects")])
    def grouped(lines):
        return [[f"{int(x):,}" if x.isdigit() else x for x in line] for line in lines]
    return {"supply64/panels.tex":macro("SupplySummary",grouped(summary))+macro("SupplyIssues",slots)+
            macro("SupplyPackets",grouped(packets))}
