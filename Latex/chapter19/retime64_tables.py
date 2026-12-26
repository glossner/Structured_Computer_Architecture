"""Derive the timing study from the two streamed runs and mapped data paths."""
from decimal import Decimal as D
import re

from lsu_tables import index
import packed64_tables as packed
from packed64.collect import BASE, CASES
from retime64.collect import BUDGETS, PARENT, TRIALS, features
from weighting_tables import macro, require, rows

CORES = [BASE, *BUDGETS]
FIELDS = "manifest observed timing depth integer products fir ports probes memory".split()


def read(load=None):
    published = load is None
    old = packed.read()
    load = load or (lambda name: rows("retime64/"+name+".csv"))
    data = {name:load(name) for name in FIELDS + ["arcs", "families"]}
    data["regeneration"] = load("regeneration")
    if published:
        data["schedules"] = load("schedules")
    for name in FIELDS:
        key = "name" if name == "timing" else "core"
        data[name] += [r for r in old[name] if r[key] in (BASE, PARENT)]
    for key in ("refs","direction","path","hashed","links"):
        data[key] = old[key]
    return data


def manifest(c):
    return packed.features(c) if c == PARENT else features(c)


def check(d, trials=TRIALS):
    packed.check(d, [BASE,PARENT,*trials], manifest=manifest)
    timing = index(d["timing"], "name")
    depth = index(d["depth"], "core")
    groups = index(d["families"], "core", "group")
    runs = index(d["observed"], "core", "key")
    emitted = index(d["regeneration"],"core")
    require(len(emitted) == 1+len(trials), "regeneration count")
    for core in [PARENT, *trials]:
        t = timing[core,]
        regen = emitted[core,]
        require(regen["measured"] == regen["current"] == t["rtl_manifest_sha256"] and
                regen["tokens"] == "0" and regen["status"] == "identical", "source identity")
        path = depth[core,]
        captures = [r for (c,_),r in groups.items() if c == core]
        worst = max(captures, key=lambda r:D(r["period_ps"]))
        require(sum(int(r["count"]) for r in captures) == int(t["flops"]), "register coverage")
        for r in captures:
            require(abs(sum(D(r[k]) for k in ("cq_ps","comb_ps","setup_ps"))
                        - D(r["period_ps"])) < D(".01"), "family decomposition")
        require(worst["launch"] == t["r2r_from"] and worst["capture"] == t["r2r_to"]
                and D(worst["period_ps"]) == D(t["r2r"]), "register boundary")
        seq = [r for r in d["arcs"] if r["core"]==core]
        require(len(seq)==1+int(path["arcs"])==1+int(worst["arcs"]), "arc count")
        require(seq[0]["out_pin"] in ("Q","QN") and seq[-1]["in_pin"]=="D", "end pins")
        for i,r in enumerate(seq):
            prev = D(seq[i-1]["arrival_ps"]) if i else D(0)
            require(int(r["step"])==i and (not i or seq[i-1]["sink"]==r["cell"])
                    and r["net"] and r["in_pin"], "cell connectivity")
            require(abs(D(r["arrival_ps"])-prev-D(r["delay_ps"])) < D(".002"), "arrival")
        require(D(seq[0]["delay_ps"])==D(t["clk_q"]) and
                max(D(r["delay_ps"]) for r in seq[1:])==D(path["max_arc_ps"])
                and max(int(r["fanout"]) for r in seq)==int(t["peak_fanout"]) and
                abs(D(seq[-1]["arrival_ps"])+D(t["setup"])-D(t["r2r"])) < D(".002"),
                "register path")
        for name in ("fir-taps","fir-sliding"):
            r, = (r for r in d["products"] if r["core"]==core and r["name"]==name)
            require((r["kernel_retired"],r["retirement_span"])==("7168","1796"), "FIR gate")
    pairs = (("bay64","cove64"),("arc64","quay64"))
    if "schedules" in d:
        proof = index(d["schedules"],"first","second","program")
        require(len(proof)==16, "schedule coverage")
        for pair in pairs:
            for k in ("o1","o3","fir-sliding","fir-taps","mul","halves","recurrence","mul-add"):
                require(re.fullmatch("[0-9a-f]{64}",proof[(*pair,k)]["sha256"]), "issue schedule")
    for left, right in pairs:
        if left not in trials or right not in trials:
            continue
        for k in CASES:
            x, y = runs[left,k], runs[right,k]
            # A tentative reservation may alter only pre-permission
            # indicators. Even the clipped-edge grants must agree.
            differences = {key for key in x if x[key] != y[key]} - {"core"}
            hints = {"contention","ready",*(f"ready{i}" for i in range(5))}
            expected = hints if right == "quay64" else set()
            require(differences == expected, "changed observation "+right)
        for name in ("integer","products","fir","ports","memory","probes"):
            def records(c):
                return [{k:v for k,v in r.items() if k!="core"} for r in d[name] if r["core"]==c]
            require(records(left)==records(right), "matched trial "+name)


def render(d, csv_text):
    check(d)
    timing = index(d["timing"], "name")
    depths = index(d["depth"], "core")
    groups = index(d["families"], "core", "group")
    ports = index(d["ports"], "core", "opt")
    runs = index(d["observed"], "core", "key")
    times, costs = packed.execution_times(d, CORES)

    def run(c):
        g,v = (costs[c,k] for k in CASES)
        return [c.capitalize(), str(g["cycles"]), f'{D(g["ipc"]):.5f}',
                str(v["cycles"]), f'{D(v["ipc"]):.5f}',
                f'{D(g["estimated_ms"]):.3f}', f'{D(v["estimated_ms"]):.3f}']

    def budget(c):
        t = timing[c,]
        break_even = D(costs[BASE,"gzu"]["estimated_ms"])*D(1e9)/D(costs[c,"gzu"]["cycles"])
        return [c.capitalize(), depths[c,]["arcs"], f'{D(t["r2r"]):.2f}', f'{D(t["overall"]):.2f}',
                f'{D(t["um2"])/1000:.2f}',f'{break_even:.2f}', f'{D(costs[c,"gzu"]["all_ms"]):.3f}']

    def endpoints(c):
        return [c.capitalize()]+[f'{D(groups[c,g]["period_ps"]):.0f}' for g in
                 ("wake", "selection", "pending", "write", "rename", "prediction")]

    def fir(c):
        p = ports[c,"o3"]
        return [c.capitalize(),str(costs[c,"o1"]["cycles"]),str(costs[c,"o3"]["cycles"]),
                p["unproven"],p["ordered_reads"],p["rob_block"],p["no_issue"]]

    def slots(c):
        r = runs[c,"gzu"]
        n = int(r["cycles"])
        ready = packed.histogram(r,"ready",n)
        grants = int(r["grants"])
        return [c.capitalize()] + [f"{v/1e6:.3f}" for v in
                (4*n-ready,ready-grants,grants-int(r["retired"]),int(r["rob"]),
                 int(r["retire0"]),int(r["linked"]))]

    def summary(c):
        g = costs[c,"gzu"]
        return [c.capitalize(), f'{D(1e6)/D(g["r2r_ps"]):.1f}',f'{D(1e6)/D(g["all_ps"]):.1f}',
                f'{D(g["ipc"]):.3f}',f'{D(g["estimated_ms"]):.3f}',f'{D(g["speedup"]):.3f}'] + [
                f'{1000*D(costs[c,k]["estimated_ms"]):.3f}' for k in ("fir-taps","o1","o3")]

    panels = macro("TimingPaths", [
        [c.capitalize()] + [f'{D(timing[c,][k]):.2f}' for k in ("clk_q","logic","setup","r2r")]
        for c in BUDGETS])
    panels += macro("TimingGU",[run(c) for c in CORES])
    panels += macro("TimingBudget",[budget(c) for c in BUDGETS])
    panels += macro("TimingEndpoints",[endpoints(c) for c in BUDGETS])
    panels += macro("TimingFIR",[fir(c) for c in BUDGETS])
    panels += macro("TimingSlots",[slots(c) for c in BUDGETS])
    panels += macro("TimingSummary",[summary(c) for c in CORES])
    return {"retime64/times.csv":csv_text(times),"retime64/panels.tex":panels}
