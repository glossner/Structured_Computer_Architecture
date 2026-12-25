"""Reconcile cumulative 64-entry DeepNyte measurements and calculate times."""
from decimal import Decimal as D
from carry64.collect import CORES, NEW, SELECTED
from weighting_tables import rows, macro, require
from lsu_tables import index

NAMES = {c: c.capitalize() for c in CORES}
NAMES.update(mulflow="Flow32")
SCHEDULES = ("mul", "halves", "recurrence", "mul-add", "fir-sliding", "fir-taps")
CASES = ("gzu", "gzu-validation")
OPTS = ("o1", "o3")


def read():
    d = {f: rows(f"carry64/{f}.csv") for f in
         ("products", "fir", "integer", "probes", "responses", "memory", "ports", "timing", "observed")}
    d.update(flow=rows("products/flow/flow.csv"),
             old_products=rows("products/flow/micro.csv"),
             old_alu=rows("retirement/controls.csv"),
             old_fir=rows("ports/fir.csv") + [dict(r, core="paced") for r in rows("lsu/fir.csv")
                                              if r["core"] == "paceds"],
             old_clocks=rows("ports/repeat.csv") + [r for r in rows("products/flow/timing.csv")
                                                     if r["name"] in CORES[:3]],
             old_gu=rows("ports/observed.csv"), refs=rows("coremark/references.csv"))
    return d


def histogram(record, prefix, clocks, words):
    bins = [int(record[prefix + str(i)]) for i in range(5)]
    require(min(bins) >= 0 and sum(bins) == clocks and
            sum(i * n for i, n in enumerate(bins)) == words, f"bad {prefix} histogram")


def check(d):
    clocks = {k: v for (k,), v in index(d["old_clocks"] + d["timing"], "name").items()}
    require(set(clocks) == set(CORES) and len(d["timing"]) == 4, "clock coverage")
    for c, r in clocks.items():
        require(D(r["overall"]) == max(D(r[k]) for k in ("r2r", "outputs", "inputs", "through"))
                and D(r["um2"]) > 0 and r["electrical"] == "0", f"clock boundary {c}")
        if c in NEW:
            terms = sum(D(r[f]) for f in ("clk_q", "logic", "setup"))
            require(abs(terms-D(r["r2r"])) <= D("0.0002"), "inconsistent stage budget")
    results = index(d["products"], "core", "name")
    old = index(d["old_products"], "design", "name")
    fir = index(d["fir"], "core", "opt")
    source = index([r for r in d["flow"] if r["name"] == "fir"], "opt")
    require(len(results) == len(CORES)*6 and len(fir) == len(CORES)*2, "missing FIR runs")
    for (c, opt), r in index(d["old_fir"], "core", "opt").items():
        require(all(fir[c,opt][k] == v for k,v in r.items()), f"control changed {c}/{opt}")
    for c in CORES:
        for k in SCHEDULES:
            r = results[c,k]
            if (c,k) in old:
                require(all(old[c,k][f] == r[f] for f in old[c,k] if f in r), "prior product changed")
            for f in ("image_sha256", "trace_sha256", "program_retired", "kernel_retired",
                      "products", "checked_outputs", "units"):
                require(r[f] == old["flow64",k][f], f"changed {k} {f}")
            n = int(r["kernel_retired"])
            for phase in ("issue","retire"):
                span = int(r[phase+"_last"]) - int(r[phase+"_first"]) + 1
                histogram(r, phase, span, n)
                if phase == "retire":
                    require(span == int(r["retirement_span"]), "retirement span")
            histogram(r, "grant", int(r["grant_span"]), int(r["products"]))
            require(int(r["cycles"]) >= int(r["retire_last"]), "truncated program")
            if c in NEW and k == "recurrence":
                require(r["adjacent_grant_gaps"] == "5*4095", "MUL grant interval")
            if c in NEW and k == "mul-add":
                require(r["adjacent_grant_gaps"] == "1*2047 5*2048", "ADD grant interval")
            if k == "fir-taps":
                require(int(r["retire4"]) == 1792 and not int(r["linked"]), "unexpected FIR grouping")
        for opt in OPTS:
            r, ref = fir[c,opt], source[opt,]
            require((r["image"],r["trace"],r["whole_retired"]) ==
                    (ref["sha256"],ref["trace_sha256"],ref["retired"]), "changed C image or stream")
            for k in ("verified_outputs","kernel_mul","kernel_retired","kernel_branches","kernel_mulsi"):
                require(r[k] == ref[k], f"changed C {k}")
            require(int(r["kernel_end"]) - int(r["kernel_start_exclusive"]) == int(r["kernel_cycles"])
                    and 0 < int(r["kernel_end"]) <= int(r["cycles"]), "wrong call boundary")
    controls = index(d["old_alu"], "core","kind","count")
    alu = index(d["integer"],"core","kind","count")
    require(len(alu) == len(CORES)*3, "integer coverage")
    for c in CORES:
        for kind, count in (("dependent","64"),("independent","4096"),("independent","32768")):
            r, ref = alu[c,kind,count], controls["sustained",kind,count]
            require(all(r[k] == ref[k] for k in ("image_sha256","trace_sha256","retired")), "ADDI stream")
            histogram(r,"group",int(r["cycles"]),int(r["retired"]))
            if c in NEW and kind == "independent":
                require(int(r["longest4"])*4 == int(count) and r["prfFull"] == "0", "lost ADDI capacity")
    check_ports(d, fir)
    check_timer(d)
    return clocks, results, fir


def check_ports(d, fir):
    attempts = index(d["ports"],"core","opt")
    probes = index(d["probes"],"core","test","wait","region")
    loads = index(d["memory"],"core","wait","region")
    beats = index(d["responses"],"core","test","wait")
    require((len(attempts),len(probes),len(loads),len(beats)) == (8,96,48,24), "memory coverage")
    for c in NEW:
        for opt in OPTS:
            r = attempts[c,opt]
            require(int(r["eligible"]) == sum(int(r[f]) for f in
                    ("unproven","port_load","port_store","successful"))
                    and r["clocks"] == fir[c,opt]["kernel_cycles"], "private attempts")
        for w in ("0","6","19"):
            for region in ("independent_loads","dependent_loads","load_use","independent_alu"):
                require(int(loads[c,w,region]["instructions"]) == (256 if region=="load_use" else 128),
                        "load coverage")
            for trial, n in (("cumulative","962"),("isolated","1090")):
                b = beats[c,trial,w]
                require(b["retired"] == n and (w == "0" or int(b["duringWait"]) > 0), "wait overlap")
                if w == "0":
                    require(min(int(b[k]) for k in ["address","data","earlyUsed"]) > 0, "missing activity")
                for region in ("integer","even","striped","cluster"):
                    r = probes[c,trial,w,region]
                    require(int(r["single"])+2*int(r["dual"]) == int(r["count"]) == 128, "grants")
                    if w == "0" and region == "integer":
                        require(r["grant_span"] == "128" and r["mode"] == "1", "integer gap")
                    if w == "0" and trial == "isolated" and region in ("even","striped"):
                        require(r["grant_span"] == r["dual"] == "64" and int(b["simultaneous"]) >= 128,
                                "paired bandwidth")


def check_timer(d):
    ref = index(d["refs"],"key")
    base = index(d["old_gu"],"core","key")
    observed = index(d["observed"],"core","key")
    require(len(observed)==2, "GU coverage")
    for key in CASES:
        r, old, gold = observed[SELECTED,key], base["pfinish",key], ref[key,]
        for f in ("image","trace","retired","begin","end","whole_retired","controls",
                  "conditional","loads","stores","products"):
            require(old[f] == r[f], f"timer comparison {f}")
        require(r["whole_retired"] == gold["retired"] and int(r["end"])-int(r["begin"]) == int(r["retired"])
                and int(r["last"])-int(r["first"])+1 == int(r["cycles"]) <= int(r["total"]), "timed window")
        histogram(r,"issue",int(r["cycles"]),int(r["grants"]))
        histogram(r,"retire",int(r["cycles"]),int(r["retired"]))
        require(int(r["issue0"]) == int(r["noPending"])+int(r["none"])
                and int(r["retire0"]) == sum(int(r[f"idle{i}"]) for i in range(6)), "GU idle")
        require(min(int(r["whole_"+f]) for f in ("earlyUsed","rasHit","simultaneous","ramCommitted"))>0,
                "inactive control or memory feature")
def render(d, csv_text):
    clock, p, f = check(d)
    timed = index(d["observed"] + d["old_gu"],"core","key")
    port = index(d["ports"],"core","opt")
    times, timers = [], []

    def interval(c, k, words, cycles, total, whole, scale):
        period, all_ps = (D(clock[c][field]) for field in ("r2r","overall"))
        unit = "ms" if scale == 10**9 else "us"
        return dict(core=c, case=k, retired=words, cycles=cycles, ipc=f"{D(words)/D(cycles):.8f}",
                    whole_retired=total, whole_cycles=whole, whole_ipc=f"{D(total)/D(whole):.8f}",
                    r2r_ps=period, all_ps=all_ps, unit=unit,
                    estimated=D(cycles)*period/scale, interface=D(cycles)*all_ps/scale,
                    whole_estimated=D(whole)*period/scale, whole_interface=D(whole)*all_ps/scale)

    for c in CORES:
        for k in SCHEDULES:
            r = p[c,k]
            times.append(interval(c,k,r["kernel_retired"],r["retirement_span"],
                                  r["program_retired"],r["cycles"],10**6))
        for k in OPTS:
            r = f[c,k]
            times.append(interval(c,k,r["kernel_retired"],r["kernel_cycles"],
                                  r["whole_retired"],r["cycles"],10**6))
    compare = ["ptag","ptwin","pfinish",SELECTED]
    for key in CASES:
        for c in compare:
            r = timed[c,key]
            timers.append(interval(c,key,r["retired"],r["cycles"],r["whole_retired"],r["total"],10**9))

    t = index(times+timers, "core","case")
    for r in times + timers:
        baseline = t["pfinish",r["case"]]
        require((r["retired"], r["whole_retired"]) ==
                (baseline["retired"], baseline["whole_retired"]), "normalization mismatch")
        r["reference"] = "pfinish"
        for prefix in ("", "whole_"):
            x, y = r[prefix+"estimated"], baseline[prefix+"estimated"]
            r[prefix+"relative_time"] = f"{x/y:.8f}"
            r[prefix+"speedup"] = f"{y/x:.8f}"

    def num(n):
        return f"{int(n):,}"

    def metrics(c,k):
        r = t[c,k]
        return [num(r["cycles"]), f'{D(r["ipc"]):.3f}', f'{r["estimated"]:.3f}']

    def pair(c, *keys):
        return [NAMES[c]] + [v for k in keys for v in metrics(c,k)]

    def timing(c):
        r = clock[c]
        return [NAMES[c],num(r["cells"]),num(r["flops"]),f'{D(r["um2"]):,.1f}',
                f'{D(r["r2r"]):,.4f}',f'{D(r["overall"]):,.4f}']

    def attempts(c,k):
        return [NAMES[c], k.upper()] + [num(port[c,k][f]) for f in
                ("eligible","unproven","port_load","port_store","successful","ordered_reads")]

    def gu(k,c):
        r = t[c,k]
        return ["Perf." if k==CASES[0] else "Valid.", NAMES[c], *metrics(c,k),
                num(r["whole_cycles"]),f'{r["whole_estimated"]:.3f}']

    def summary(c):
        r = clock[c]
        return [NAMES[c], "64" if c in NEW or c in ("flow64","pair64") else "32",
                f'{D(1000000)/D(r["r2r"]):.1f}', f'{D(1000000)/D(r["overall"]):.1f}'] + [
                   value for k in ("fir-taps","o1","o3")
                   for value in [f'{D(t[c,k]["ipc"]):.3f}', f'{t[c,k]["estimated"]:.3f}']]

    group = ["mulflow", "flow64", "pair64","ptag","ptwin","pfinish", *NEW]
    panels = "% Generated from checked counts by carry64_tables.py.\n"
    panels += macro("CarryRegisters", [[NAMES[c],num(p[c,"mul"]["retirement_span"]),
                                        *metrics(c,"fir-taps"),*metrics(c,"fir-sliding")] for c in CORES])
    panels += macro("CarryCalls", [pair(c,"o1","o3") for c in CORES])
    panels += macro("CarryClocks", [timing(c) for c in group])
    panels += macro("CarryMemory", [attempts(c,k) for k in OPTS for c in NEW])
    panels += macro("CarryTimer", [gu(k,c) for k in CASES for c in compare])
    panels += macro("CarrySummary", [summary(c) for c in group])
    return {"carry64/panels.tex":panels, "carry64/times.csv":csv_text(times),
            "carry64/timer.csv":csv_text(timers)}
