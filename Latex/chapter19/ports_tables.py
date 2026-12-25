"""Validate the same-image DeepNyte comparisons and derive Chapter 19 tables."""
from decimal import Decimal as D
from statistics import geometric_mean
from weighting_tables import rows, require, macro
from lsu_tables import index
from ports.collect import CPUS, DUAL, CASES

NAMES = {"paceds": "Paced", "tag": "Tag+Z", "mulflow": "Flow32"}
NAMES.update({c:c.capitalize() for c in CPUS})
MAIN = ["paceds", *CPUS]
TIMER = ["mulflow", "tag", *MAIN]
OPTS = ("o1", "o3")
LATE = ("plink","pburst","pfinish")
PARENT = dict(zip(CPUS, "paceds pstack pahead ptag ptag pqueue ptwin pslice pburst".split()))


def read():
    data = {f:rows(f"ports/{f}.csv") for f in
            ("hardware","observed","timing","micro","fir","kernel","bound","probes","responses","relax","repeat","occupancy","trace")}
    data.update(flow=rows("products/flow/flow.csv"),
                baseline=rows("lsu/hardware.csv"), paced=rows("lsu/observed.csv"),
                old_timing=rows("lsu/timing.csv"), old_fir=rows("lsu/fir.csv"),
                old_micro=rows("lsu/micro.csv"), control=rows("coremark/observed.csv"),
                flow_map=rows("products/flow/timing.csv"), tag=rows("scalar_zmmul/hundred.csv"),
                tag_map=rows("scalar_zmmul/mapped.csv"), prior=rows("lsu/bound.csv"))
    return data


def paced(table):
    return [r for r in table if r["core"] == "paceds"]


def check(data):
    chips = data["timing"] + [r for r in data["old_timing"] if r["name"] == "paceds"]
    chips += [r for r in data["flow_map"] if r["name"] == "mulflow"]
    chips += [dict(r,name="tag") for r in data["tag_map"] if r["core"] == "tag"]
    clock = {c:r for (c,),r in index(chips, "name").items()}
    require(clock.keys() == set(TIMER), "Missing clock")
    for c,r in clock.items():
        require(D(r["overall"]) >= D(r["r2r"]) > 0 and int(r["electrical"]) == 0
                and int(r["cells"]) > int(r["flops"]) > 0 and D(r["um2"]) > 0,
                f"Invalid mapped data for {c}")
        if c in CPUS:
            require(D(r["overall"]) == max(D(r[k]) for k in ("r2r","inputs","outputs","through")),
                    "All-path mismatch")
            require(abs(D(r["r2r"]) - sum(D(r[k]) for k in ("clk_q","logic","setup")))
                    <= D("0.0003"), "Timing components do not sum")
            require(all(len(r[k]) == 64 for k in ("netlist_sha256","rtl_manifest_sha256")),
                    "Missing map provenance")
    repeat = index(data["repeat"],"name")
    require(repeat.keys() == {(c,) for c in ["paced", *CPUS]}, "Integrated map coverage")
    for (c,),r in repeat.items():
        require(int(r["electrical"]) == 0 and D(r["overall"]) >= D(r["r2r"]) > 0 and
                D(r["overall"]) == max(D(r[k]) for k in ("r2r","inputs","outputs","through"))
                and int(r["cells"]) > int(r["flops"]) > 0 and D(r["um2"]) > 0 and
                all(len(r[k]) == 64 for k in ("netlist_sha256","rtl_manifest_sha256")),
                f"Invalid repeat map for {c}")
        prior = clock["paceds" if c == "paced" else c]
        shared = ("r2r","r2r_from","r2r_to","overall","overall_from","overall_to",
                  "flops","clk_q","logic","setup","peak_fanout")
        require(all(r[k] == prior[k] for k in shared), "Integrated timing changed")
        delta = int(r["cells"]) - int(prior["cells"]), D(r["um2"]) - D(prior["um2"])
        require(delta == ((5, D("0.01458")) if c == "pburst" else (0, D(0))),
                "Integrated cell count or area changed")
    flow = index(data["flow"], "opt","name")
    require(len(flow) == 45 and ("archive","dsp") in flow and
            all(sum(o == opt for o,_ in flow) == 22 for opt in OPTS), "Input cohorts")
    sweep = index(data["relax"],"opt","name")
    require(sweep.keys() == flow.keys(), "Whole-program bound cohort")
    for k,r in sweep.items():
        floors = [int(r["load"+str(i)]) for i in range(1,6)]
        require(floors == sorted(floors) and floors[0] > 0 and
                r["retired"] == flow[k]["retired"] and r["trace"] == flow[k]["trace_sha256"],
                "Whole-program latency sweep")
    baseline = paced(data["baseline"])
    raw = index(data["occupancy"],"opt","name")
    require(raw.keys() == flow.keys(), "Missing Paced occupancy")
    enriched = []
    for r in baseline:
        old = raw[r["opt"],r["name"]]
        require(all(old[k] == r[k] for k in ("core","cycles","trace")), "Changed control")
        enriched.append(dict(r,**old))
    batch = index(enriched + data["hardware"], "core","opt","name")
    require(batch.keys() == {(c,*k) for c in MAIN for k in flow}, "Incomplete hardware matrix")
    for (c,opt,name), r in batch.items():
        ref = flow[opt,name]
        require(r["image"] == ref["sha256"] and r["trace"] == ref["trace_sha256"]
                and r["retired"] == ref["retired"] and r["result"] == ref["expected"],
                f"Stream mismatch {c} {opt} {name}")
        require(int(sweep[opt,name]["load5"]) <= int(r["cycles"]), "Faster than relaxed trace")
        require(all(0 <= int(r[key]) <= cap*int(r["cycles"]) for key,cap in
                    (("occupiedRows",8),("pending",32),("issued",4),("robFull",1),
                     ("prfFull",1),("contention",1),("memConflict",1))), "Invalid pressure counts")
        groups = [int(r[f"group{i}"]) for i in range(5)]
        require(sum(groups) == int(r["cycles"]) and
                sum(i*n for i,n in enumerate(groups)) == int(r["retired"]), "Retirement counts")
        require(int(r["ramCommitted"]) <= min(int(r["loads"]),int(r["ramHit"])) and
                int(r["ramHit"]) <= int(r["ramEligible"]) and r["forwarded"] == "0",
                "Private completion counts")
        if c in CPUS:
            require(int(r["branchMiss"]) + int(r["jalrMiss"]) == int(r["redirects"]),
                    "Redirect classes")
            require(bool(r["served2"]) == (c in DUAL), "Port count")
            if c in DUAL:
                require(int(r["offers2"]) >= int(r["served2"]) >= int(r["simultaneous"]) and
                        int(r["ramHit"]) >= 2*int(r["simultaneous"]), "Dual responses")
        if c in ("pslice","pfinish"):
            control = batch[PARENT[c],opt,name]
            require(all(r[k] == control[k] for k in r if k != "core"),
                    f"Retiming changed cycle behavior {c} {opt} {name}")
    gu = [r for r in data["control"] if r["key"] in CASES]
    timed = index(gu + data["tag"] + paced(data["paced"]) + data["observed"], "core","key")
    require(timed.keys() == {(c,k) for c in TIMER for k in CASES}, "Timer cases")
    for (c,k),r in timed.items():
        ref = timed["mulflow",k]
        require(all(r[f] == ref[f] for f in ("image","trace","begin","end","retired",
                    "controls","products","loads","stores","conditional")), "Changed timer input")
        t = int(r["cycles"])
        require(int(r["last"]) - int(r["first"]) + 1 == t <= int(r["total"]) and
                int(r["end"]) - int(r["begin"]) == int(r["retired"]), "Timer boundaries")
        for field,count in (("issue","grants"), ("retire","retired")):
            h = [int(r[field+str(i)]) for i in range(5)]
            require(sum(h) == t and sum(i*v for i,v in enumerate(h)) == int(r[count]),
                    "Issue or retire histogram")
        require(int(r["issue0"]) == int(r["noPending"]) + int(r["none"]) and
                sum(int(r[f"idle{i}"]) for i in range(6)) == int(r["retire0"]), "Idle partition")
        if c in CPUS:
            require(int(r["whole_redirects"]) == int(r["whole_jalrMiss"]) + int(r["whole_branchMiss"])
                    and int(r["whole_redirects"]) >= int(r["redirects"]), "Mixed timer scopes")
            # The timer's binding transfers omit private completions. Both
            # timer endpoints are in register code. Bound the remaining
            # completions by the exact number of loads outside the timer.
            loads = int(r["loads"])
            outside = int(r["whole_loads"]) - loads
            completed = loads + int(r["stores"]) - int(r["access"])
            whole = int(r["whole_ramCommitted"])
            require(0 <= completed <= loads and 0 <= whole - completed <= outside,
                    "Timer vs whole-image private completions")
            require(whole <= int(r["whole_ramHit"]) <= int(r["whole_ramEligible"]),
                    "Whole-image responses")
            if c in DUAL:
                require(0 <= int(r["whole_simultaneous"]) <= int(r["whole_served2"])
                        <= int(r["whole_offers2"]) and
                        2*int(r["whole_simultaneous"]) <= int(r["whole_ramHit"]),
                        "Whole-image paired responses")
            if c in ("pslice","pfinish"):
                require(all(r[f] == timed[PARENT[c],k][f] for f in r if f != "core"),
                        f"Retiming changed GU {c} {k}")
    bound = index(data["bound"], "load")
    require(bound.keys() == {(str(n),) for n in range(1,6)}, "Missing load sensitivity")
    previous = 0
    for i in range(1,6):
        b = bound[str(i),]
        require((b["alu"],b["product"],b["retired"]) == ("1","5",timed["paceds","gzu"]["retired"])
                and previous < int(b["clocks"]), "Dependency relaxation")
        previous = int(b["clocks"])
    require(all(int(timed[c,"gzu"]["cycles"]) >= previous for c in MAIN), "Invalid cycle floor")
    fir = index(data["fir"] + paced(data["old_fir"]), "core","opt")
    require(fir.keys() == {(c,o) for c in MAIN for o in OPTS}, "FIR matrix")
    for (c,o),r in fir.items():
        program = batch[c,o,"fir"]
        require(all(r[k] == program[k] for k in ("image","trace","cycles")) and
                all(r[k] == flow[o,"fir"][k] for k in
                    ("kernel_retired","verified_outputs","kernel_branches","kernel_mul"))
                and int(r["kernel_end"]) - int(r["kernel_start_exclusive"]) == int(r["kernel_cycles"]),
                "FIR identity or interval")
    kernel = index(data["kernel"], "core","opt")
    require(kernel.keys() == {(c,o) for c in CPUS[2:] for o in OPTS}, "Missing FIR port run")
    for k,r in kernel.items():
        require(r["clocks"] == fir[k]["kernel_cycles"] and int(r["eligible"]) ==
                sum(int(r[f]) for f in ("unproven","port_load","port_store","successful"))
                and int(r["ordered_writes"]) == 1024 and
                2*int(r["simultaneous"]) <= int(r["successful"]), "FIR port partition")
    micro = index(data["micro"] + paced(data["old_micro"]), "core","wait","region")
    probes = index(data["probes"], "core","wait","region")
    responses = index(data["responses"], "core","wait")
    waits = ("0","6","19")
    require(micro.keys() == {(c,w,k) for c in MAIN for w in waits for k in
            ("independent_loads","dependent_loads","load_use","independent_alu")}, "Micro matrix")
    require(probes.keys() == {(c,w,k) for c in CPUS for w in waits for k in
            ("integer","striped","even","cluster")}, "Probe matrix")
    require(responses.keys() == {(c,w) for c in DUAL for w in waits}, "Missing response log")
    for c in CPUS:
        gap = 1 if c in LATE else 4 if c in CPUS[:2] else 2
        require(int(probes[c,"0","integer"]["grant_span"]) == 1 + 127*gap, "ALU recurrence")
        for region in ("striped","even","cluster"):
            r = probes[c,"0",region]
            dual = c in DUAL and region != "cluster"
            require(int(r["dual"]) == (64 if dual else 0) and
                    int(r["single"]) == (0 if dual else 128), "Bank throughput")
        if c in DUAL:
            require(all(micro[c,"0","independent_loads"][k] == "64" for k in
                        ("grant_span","retire_span")), "Independent load throughput")
            for w in waits:
                r = responses[c,w]
                require(r["retired"] == "962" and int(r["served2"]) >= int(r["simultaneous"]),
                        "Port response coverage")
                if w == "0":
                    require(int(r["simultaneous"]) >= 128 and int(r["address_parts"]) > 0
                            and int(r["data_parts"]) > 0, "Missing split store or dual reads")
                else:
                    require(int(r["duringWait"]) > 0, "Secondary failed to progress")
    require(len(data["trace"]) == 8, "Missing load trace")
    for i,r in enumerate(data["trace"]):
        require(int(r["pc"],16) == 0x800004f0 + 4*i and
                int(r["bank"]) == i%4 and int(r["port"]) == i%2 and
                int(r["grant"]) == 213+i//2 and int(r["response"]) == 216+i//2 and
                int(r["status"]) == 17 and int(r["retire"]) == (220,220,221,222)[i//2],
                "Load issue, physical response or retirement changed")
    return clock, batch, timed, fir, kernel, micro, probes


def render(data, csv_text):
    clock, batch, timed, fir, kernel, micro, probes = check(data)
    def ms(c, cycles, boundary="r2r"):
        return int(cycles)*D(clock[c][boundary])/10**9

    def mhz(c, boundary="r2r"):
        return D(10**6)/D(clock[c][boundary])

    def performance(c,r):
        t = int(r["cycles"])
        return dict(core=c, retired=r["retired"], cycles=t, ipc=f'{D(r["retired"])/t:.8f}',
                    ps=clock[c]["r2r"], all_ps=clock[c]["overall"],
                    estimated_ms=ms(c,t), all_ms=ms(c,t,"overall"),
                    image=r["image"], trace=r["trace"])

    def pressure(records):
        def total(k):
            return sum(int(r[k]) for r in records)
        t = total("cycles")
        return dict(avg_rows=f'{total("occupiedRows")/t:.6f}',
                    avg_pending=f'{total("pending")/t:.6f}',
                    blocked_rob_pct=f'{100*total("robFull")/t:.6f}',
                    blocked_prf_pct=f'{100*total("prfFull")/t:.6f}',
                    issue_used_pct=f'{25*total("issued")/t:.6f}',
                    contended_pct=f'{100*total("contention")/t:.6f}',
                    mem_conflict_pct=f'{100*total("memConflict")/t:.6f}',
                    no_retire_pct=f'{100*total("group0")/t:.6f}',
                    retire4_pct=f'{100*total("group4")/t:.6f}')

    timer, times, totals, aggregate, activity = [], [], [], [], []
    for key in CASES:
        for c in TIMER:
            x = performance(c,timed[c,key])
            base = PARENT.get(c)
            gain = ""
            if base:
                gain = f'{ms(base,timed[base,key]["cycles"])/x["estimated_ms"]:.8f}'
            timer.append(dict(key=key, **x, parent=base or "", parent_speedup=gain))
    for opt,name in index(data["flow"], "opt","name"):
        ref = ms("paceds",batch["paceds",opt,name]["cycles"])
        for c in MAIN:
            x = performance(c,batch[c,opt,name])
            times.append(dict(opt=opt, name=name, **x, **pressure([batch[c,opt,name]]),
                              relative=f'{x["estimated_ms"]/ref:.8f}',
                              speedup=f'{ref/x["estimated_ms"]:.8f}'))
    for opt in OPTS:
        for c in MAIN:
            runs = [r for r in times if r["opt"] == opt and r["core"] == c]
            n = sum(int(r["retired"]) for r in runs)
            t = sum(r["cycles"] for r in runs)
            gm = geometric_mean(int(r["retired"])/r["cycles"] for r in runs)
            wins = sum(r["estimated_ms"] < ms("paceds",batch["paceds",opt,r["name"]]["cycles"])
                       for r in runs)
            if c == "paceds":
                ref = ms(c,t)
            ratio = ms(c,t)/ref
            counts = pressure([batch[c,opt,r["name"]] for r in runs])
            if c in ("paceds","ptag","plink","pqueue","ptwin","pfinish"):
                activity.append([opt.upper(), NAMES[c], *[f'{D(counts[k]):.2f}' for k in
                    ("avg_rows","avg_pending","blocked_rob_pct","issue_used_pct",
                     "contended_pct","no_retire_pct","retire4_pct")]])
            totals.append(dict(opt=opt, core=c, retired=n, cycles=t, **counts, weighted_ipc=f"{D(n)/t:.8f}",
                               gm_ipc=f"{gm:.8f}", clock_mhz=f"{mhz(c):.5f}",
                               all_mhz=f'{mhz(c,"overall"):.5f}', estimated_ms=ms(c,t),
                               all_ms=ms(c,t,"overall"), faster=wins, relative=f"{ratio:.8f}",
                               speedup=f"{1/ratio:.8f}"))
            aggregate.append([opt.upper(), NAMES[c], f"{t:,}",f"{n/t:.3f}",f"{gm:.3f}",
                              f"{mhz(c):.0f}",f'{mhz(c,"overall"):.0f}',f"{ms(c,t):.2f}",
                              f"{ratio:.3f}",f"{1/ratio:.3f}"])
    tex = "% Generated by ports_tables.py from checked records.\n"
    tex += macro("PortTotals",aggregate) + macro("PortPressure",activity)
    tex += macro("PortTimer",[[NAMES[c],f'{int(timed[c,"gzu"]["cycles"]):,}',
        f'{int(timed[c,"gzu"]["retired"])/int(timed[c,"gzu"]["cycles"]):.4f}',
        f'{D(clock[c]["r2r"]):.2f}',f'{ms(c,timed[c,"gzu"]["cycles"]):.3f}',
        f'{ms(c,timed[c,"gzu"]["cycles"],"overall"):.3f}',
        f'{int(timed[c,"gzu-validation"]["cycles"]):,}',
        f'{ms(c,timed[c,"gzu-validation"]["cycles"]):.3f}'] for c in TIMER])
    tex += macro("PortBudget",[[NAMES[c], f'{D(clock[c]["um2"]):,.0f}',
        f'{int(clock[c]["flops"]):,}',*[f'{D(clock[c][k]):.2f}' for k in
        ("clk_q","logic","setup","r2r","overall")]] for c in MAIN])
    stats, idle, pairs = [], [], []
    for c in MAIN:
        r = timed[c,"gzu"]
        t = int(r["cycles"])
        stats.append([NAMES[c],*[f"{100*int(r[k])/t:.1f}" for k in
                     ("fullRows","rob","issue0","retire0")], f'{int(r["access"])-int(r["stores"]):,}',
                     f'{int(r["issue4"]):,}',f'{int(r["retire4"]):,}'])
        idle.append([NAMES[c], *[f'{int(r["idle"+str(j)])/1e6:.3f}' for j in range(6)],
                     f'{int(r["retire0"])/1e6:.3f}'])
        if c in DUAL:
            pairs.append([NAMES[c], *[f'{int(r["whole_"+k]):,}' for k in
                          ("retired","served2","simultaneous")],
                          f'{int(r["whole_ramHit"]):,}',f'{int(r["whole_ramCommitted"]):,}'])
    tex += macro("PortUsage",stats) + macro("PortIdle",idle) + macro("PortPairs",pairs)
    tex += macro("PortProbes", [[NAMES[c],probes[c,"0","integer"]["grant_span"],
        probes[c,"0","integer"]["mode"], *[micro[c,"0","independent_loads"][k]
        for k in ("grant_span","retire_span")], probes[c,"0","cluster"]["grant_span"],
        micro[c,"0","dependent_loads"]["retire_span"]] for c in CPUS])
    tex += macro("PortTrace",[
        [r["pc"],r["bank"],r["grant"],r["port"],r["response"],r["retire"]]
        for r in data["trace"]])
    fir_rows, kernels = [], []
    for o in OPTS:
        for c in MAIN:
            r = fir[c,o]
            n,t = int(r["kernel_retired"]), int(r["kernel_cycles"])
            fir_rows.append(dict(core=c, opt=o, kernel_retired=n, kernel_cycles=t,
                ipc=f"{n/t:.8f}", estimated_us=ms(c,t)*1000, all_us=ms(c,t,"overall")*1000,
                full_cycles=r["cycles"], full_us=ms(c,r["cycles"])*1000))
            if (c,o) in kernel:
                b = kernel[c,o]
                kernels.append([o.upper(),NAMES[c], f"{t:,}", f"{n/t:.3f}",f"{ms(c,t)*1000:.3f}",
                    *[f"{int(b[f]):,}" for f in ("unproven","port_load","port_store","ordered_reads")]])
    tex += macro("PortFir",kernels)
    tex += macro("PortBound",[[r["load"],f'{int(r["clocks"]):,}',
                f'{int(r["retired"])/int(r["clocks"]):.4f}'] for r in reversed(data["bound"])])
    sweep = index(data["relax"],"opt","name")
    for opt,suffix in zip(OPTS,("One","Three")):
        groups = []
        for o,n in index(data["flow"], "opt","name"):
            if o != opt:
                continue
            ref = ms("paceds",batch["paceds",o,n]["cycles"])
            comparison = [ms(c,batch[c,o,n]["cycles"]) for c in ("ptag","plink","ptwin","pfinish")]
            groups.append([n.replace("_",r"\_"), f'{int(batch["paceds",o,n]["retired"]):,}',
                f"{ref:.4f}", *[f"{value:.4f}" for value in comparison],
                f'{int(sweep[o,n]["retired"])/int(sweep[o,n]["load5"]):.2f}'])
        tex += macro("PortPrograms"+suffix,groups)
    return {"ports/panels.tex":tex, "ports/times.csv":csv_text(times),
            "ports/totals.csv":csv_text(totals), "ports/timer.csv":csv_text(timer),
            "ports/filter.csv":csv_text(fir_rows)}
