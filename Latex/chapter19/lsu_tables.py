"""Keep elapsed time, retirement windows and synthesized timing paired by design."""
from decimal import Decimal as D
from statistics import geometric_mean
from weighting_tables import rows, macro, require

PATH = "lsu/"
NAMES = dict(mul4="Local C", mulflow="Flow32", rapid="Rapid A", swift="Swift A",
             rapidb="Rapid B", swiftb="Swift B", swiftc="Page", paced="Paced A", pacedb="Paced B",
             rapids="Rapid", swifts="Swift", paceds="Paced")
TRIAL = ("rapidb", "swiftb", "pacedb")
FINAL = ("rapids", "swifts", "paceds")
CORES = ("mul4", "mulflow") + FINAL
OPTS = ("o1", "o3")
GU = ("gzu", "gzu-validation")


def read():
    data = {name: rows(PATH + name + ".csv") for name in
            ["hardware", "timing", "micro", "observed", "short", "bound", "relax", "fir"]}
    data.update(flow=rows("products/flow/flow.csv"), old=rows("products/flow/time.csv"),
                control=rows("products/flow/timing.csv"), gu=rows("coremark/observed.csv"))
    return data


def index(data, *fields):
    result = {tuple(row[field] for field in fields): row for row in data}
    require(len(result) == len(data), "Duplicate LSU observation")
    return result


def check(data):
    old = [r for r in data["control"] if r["name"] in CORES[:2]]
    clock = {k:r for (k,),r in index(old + data["timing"], "name").items()}
    require(clock.keys() == NAMES.keys(), "Missing or unexpected mapping")
    for core, row in clock.items():
        require(int(row["electrical"]) == 0, "Electrical check failure")
        require(D(row["overall"]) >= D(row["r2r"]) > 0 and
                D(row["um2"]) > 0 and int(row["cells"]) > int(row["flops"]) > 0,
                f"Invalid timing for {core}")
        require(D(row["overall"]) == max(D(row[k]) for k in ("inputs","outputs","r2r","through")),
                "Inconsistent all-path limit")
    for row in data["timing"]:
        require(abs(sum(D(row[k]) for k in ("clk_q","logic","setup")) - D(row["r2r"]))
                <= D("0.0003") and int(row["peak_fanout"]) >= 1, "Incorrect R2R breakdown")
    flow = index(data["flow"], "opt", "name")
    require(len(flow) == 45 and ("archive", "dsp") in flow, "Unexpected reference set")
    programs = {k[1] for k in flow if k[0] == "o1"}
    require(len(programs) == 22 and programs == {k[1] for k in flow if k[0]=="o3"},
            "Mismatched optimization cohorts")
    runs = index(data["hardware"], "core", "opt", "name")
    require(runs.keys() == {(c,*k) for k in flow for c in TRIAL + FINAL}, "Missing hardware run")
    relax = index(data["relax"], "opt", "name")
    require(relax.keys() == flow.keys(), "Missing relaxation")
    for row in data["relax"] + data["bound"]:
        require(int(row["alu4_load5"]) >= max(int(row["alu4_load0"]),int(row["alu2_load5"]))
                and int(row["alu2_load5"]) >= int(row["alu2_load2"]) >= int(row["unit"]) > 0,
                "Nonmonotonic dependency floor")
    for key, base in flow.items():
        limit = relax[key]
        require(limit["trace"] == base["trace_sha256"] and limit["retired"] == base["retired"],
                "Relaxation of wrong stream")
        for core in TRIAL + FINAL:
            r = runs[(core,*key)]
            require(r["trace"] == base["trace_sha256"] and r["image"] == base["sha256"]
                    and r["retired"] == base["retired"] and r["result"] == base["expected"],
                    f"Retirement or output mismatch for {key}")
            hist = [int(r["group"+str(k)]) for k in range(5)]
            require(sum(hist) == int(r["cycles"]) and sum(i*h for i,h in enumerate(hist))
                    == int(r["retired"]), "Wrong retirement histogram")
            require(int(r["cycles"]) >= int(limit["alu4_load5"]) > 0, "Invalid dependency floor")
            require(0 <= int(r["ramCommitted"]) <= min(int(r["ramHit"]),int(r["loads"])),
                    "Impossible private read count")
            require(int(r["ramDisjoint"]) + int(r["ramCover"]) <= int(r["ramHit"]),
                    "Too many store hits")
            if core in FINAL:
                require(int(r["forwarded"]) == 0, "Unqualified bypass")
            if core in ("rapidb","rapids"):
                require(int(r["ramDisjoint"]) == int(r["ramCover"]) == 0, "No store lookup on Rapid")
    fir = index(data["fir"], "core","opt")
    require(fir.keys()=={(c,o) for c in TRIAL + FINAL for o in OPTS}, "FIR cohort")
    for (c,o),r in fir.items():
        ref = flow[o,"fir"]
        require(all(r[k] == runs[c,o,"fir"][k] for k in ("trace","image","cycles"))
                and all(r[k] == ref[k] for k in ("kernel_retired","kernel_mul","kernel_branches",
                        "verified_outputs")), "FIR output or stream")
        require(int(r["kernel_cycles"]) == int(r["kernel_end"])-int(r["kernel_start_exclusive"])
                and 0 < int(r["kernel_cycles"]) < int(r["cycles"]), "FIR interval")
    gu = {r["key"]:r for r in data["gu"] if r["key"] in GU}
    timed = index(data["observed"], "core", "key")
    expected = {(c,k) for c in TRIAL + FINAL for k in GU} | {(c,"gzu") for c in ("rapid","swift","paced")}
    require(timed.keys()==expected, "Missing GU result")
    for (c,k),r in timed.items():
        require(all(r[f]==gu[k][f] for f in ("image","trace","retired","begin","end","loads",
                    "stores","products","controls","conditional")), "Changed CoreMark input or interval")
        clocks = int(r["cycles"])
        require(clocks == int(r["last"])-int(r["first"])+1 and
                int(r["retired"]) == int(r["end"])-int(r["begin"]), "Clock vs record index")
        for name,count in (("issue", "grants"),("retire","retired")):
            h = [int(r[name+str(i)]) for i in range(5)]
            require(sum(h) == clocks and sum(i*x for i,x in enumerate(h)) == int(r[count]),
                    "Inconsistent CoreMark histogram")
        require(sum(int(r[f"idle{i}"]) for i in range(6))==int(r["retire0"]), "Idle overlap")
        if c in FINAL:
            require(int(r["split"]) == 0 and int(r["stores"]) <= int(r["access"]) <=
                    int(r["stores"])+int(r["loads"]), "Binding port count or timer split")
            require(int(r["ramCommitted"]) >= int(r["loads"])+int(r["stores"])-int(r["access"]),
                    "Missing survived reads")
        if c in TRIAL and k == "gzu":
            prior = timed[c[:-1],k]
            require(all(r[f] == prior[f] for f in prior if f != "core"), "Timing refactor changed cycles")
        require(int(r["issue0"]) == int(r["noPending"]) + int(r["none"]),
                "No-grant partition")
        require(int(r["stores"]) <= int(r["memEnd"]) <= int(r["loads"])+int(r["stores"]),
                "Bad memory tail")
        require(0 < int(r["ramCommitted"]) <= int(r["ramHit"]) <= int(r["ramEligible"]),
                "Impossible GU private read counts")
        require(int(r["total"]) >= clocks > 0, "Bad timer length")
    for key in GU:
        timed["mulflow",key] = gu[key]
    bound, = data["bound"]
    require(bound["retired"]==gu["gzu"]["retired"] and all(
        int(bound["alu4_load5"]) <= int(timed[c,"gzu"]["cycles"]) for c in CORES[1:]),
        "Invalid GU dependency floor")
    short = {c:r for (c,),r in index(data["short"],"core").items()}
    require(short.keys()==NAMES.keys()-{"mul4"}, "Missing intermediate short result")
    for c,r in short.items():
        base = flow["o1","coremark"]
        require(r["trace"] == base["trace_sha256"] and r["image"] == base["sha256"] and
                r["retired"] == base["retired"] and r["result"] == "1", "Short CRC/trace mismatch")
        if c in TRIAL + FINAL:
            require(r["cycles"]==runs[c,"o1","coremark"]["cycles"], "Short run changed")
    require(short["mulflow"]["cycles"] == flow["o1","coremark"]["cycles"], "Control changed")
    micro = index(data["micro"],"core","wait","region")
    require(micro.keys()=={(c,w,n) for c in ("mulflow",) + TRIAL + FINAL
            for w in ("0","6","19") for n in
            ("independent_loads","dependent_loads","load_use","independent_alu")}, "Micro scope")
    for (_,_,region),r in micro.items():
        require(bool(r["gaps"]) == (region in ("dependent_loads","load_use")), "Missing gaps")
        require(int(r["retire_span"]) * 4 >= int(r["instructions"]), "Impossible retirement width")
        require(int(r["instructions"]) == (256 if region=="load_use" else 128), "ROI length")
        if r["gaps"]:
            require(sum(int(g.split("x")[1]) for g in r["gaps"].split()) ==
                    (128 if region=="load_use" else 127), "Missing grant")
    return clock, flow, runs, timed, short, micro


def render(data, csv_text):
    clock, flow, runs, timed, short, micro = check(data)
    prior = index([r for r in data["old"] if r["scope"]=="program" and
                   r["design"] in CORES[:2]],"design","opt","name")
    def cost(core, cycles, boundary="r2r"):
        return int(cycles)*D(clock[core][boundary])/10**9
    def freq(core, boundary="r2r"):
        return D(10**6)/D(clock[core][boundary])
    times, totals = [], []
    for (opt,name),ref in flow.items():
        ref_ms = cost("mulflow",ref["cycles"])
        for c in CORES + TRIAL:
            r = (prior if c in CORES[:2] else runs)[c,opt,name]
            require(r["image"]==ref["sha256"] and r["trace"]==ref["trace_sha256"]
                    and r["retired"]==ref["retired"], "Control identity")
            ticks = int(r["cycles"])
            ms = cost(c,ticks)
            times.append(dict(opt=opt, name=name, core=c, retired=r["retired"], cycles=ticks,
                ipc=f'{D(r["retired"])/ticks:.8f}', ps=clock[c]["r2r"], estimated_ms=ms,
                all_ms=cost(c,ticks,"overall"), relative=f"{ms/ref_ms:.8f}", speedup=f"{ref_ms/ms:.8f}",
                image=r["image"], trace=r["trace"]))
    suite = []
    for opt in OPTS:
        ref_ms = sum(r["estimated_ms"] for r in times if r["opt"] == opt and r["core"] == "mulflow")
        for c in CORES + TRIAL:
            batch = [r for r in times if r["core"]==c and r["opt"]==opt]
            n = sum(int(r["retired"]) for r in batch)
            ticks = sum(r["cycles"] for r in batch)
            ms = cost(c,ticks)
            wins = sum(r["estimated_ms"] < cost("mulflow",flow[opt,r["name"]]["cycles"]) for r in batch)
            gm = geometric_mean(int(r["retired"])/r["cycles"] for r in batch)
            totals.append(dict(opt=opt,core=c,retired=n,cycles=ticks,weighted_ipc=f"{D(n)/ticks:.8f}",
                gm_ipc=f"{gm:.8f}",estimated_ms=ms,all_ms=cost(c,ticks,"overall"),faster=wins,
                relative=f"{ms/ref_ms:.8f}",speedup=f"{ref_ms/ms:.8f}"))
            if c in TRIAL:
                continue
            suite.append([opt.upper(),NAMES[c],f"{ticks:,}",f"{n/ticks:.3f}",f"{gm:.3f}",
                          f"{freq(c):.0f}",f'{freq(c,"overall"):.0f}',f"{ms:.2f}",
                          f"{ms/ref_ms:.3f}", f"{ref_ms/ms:.3f}"])
    text = "% Generated by lsu_tables.py from integer counts and mapped ps.\n"
    text += macro("LsuTotals",suite)
    text += macro("LsuStages",[[NAMES[c], f'{D(clock[c]["um2"]):,.0f}',
        f'{D(clock[c]["r2r"]):.4f}', f'{D(clock[c]["overall"]):.4f}',
        f'{int(short[c]["cycles"]):,}', f'{cost(c,short[c]["cycles"])*1000:.2f}']
        for c in ("mulflow","rapid","swift","rapidb","swiftb","swiftc","paced","pacedb") + FINAL])
    text += macro("LsuPaths",[[NAMES[c], *[f"{D(clock[c][k]):.2f}" for k in
        ("clk_q","logic","setup","r2r")], clock[c]["peak_fanout"]]
        for c in ("swift","swiftb","swiftc","paced","pacedb","paceds")])
    text += macro("LsuMicro",[[NAMES[c], *[micro[c,"0",r]["retire_span"] for r in
        ("independent_loads","dependent_loads","load_use","independent_alu")]]
        for c in CORES[1:]])
    timed_rows, gu, idle, memory = [], [], [], []
    for k in GU:
        for c in CORES[1:] + TRIAL + (("rapid","swift","paced") if k=="gzu" else ()):
            r = timed[c,k]
            n, ticks = int(r["retired"]), int(r["cycles"])
            ms = cost(c,ticks)
            timed_rows.append(dict(key=k,core=c,retired=n,cycles=ticks,ipc=f"{n/ticks:.8f}",
                estimated_ms=ms,all_ms=cost(c,ticks,"overall"),r2r=clock[c]["r2r"],
                overall=clock[c]["overall"],image=r["image"],trace=r["trace"]))
            if k!="gzu" or c not in CORES:
                continue
            gu.append([NAMES[c],f"{ticks:,}",f"{n/ticks:.4f}",f"{ms:.3f}",
                       f'{cost(c,ticks,"overall"):.3f}',
                       f'{100*int(r["rob"])/ticks:.1f}', f'{100*int(r["issue0"])/ticks:.1f}'])
            memory.append([NAMES[c], f'{int(r["access"]):,}', f'{int(r["memEnd"]):,}',
                           f'{int(r["none"]):,}', f'{int(r["issue4"]):,}', f'{int(r["retire4"]):,}'])
            idle.append([NAMES[c],*[f'{int(r[f"idle{i}"])/1e6:.3f}' for i in range(6)],
                         f'{int(r["retire0"])/1e6:.3f}'])
    text += macro("LsuGu",gu) + macro("LsuIdle",idle)
    text += macro("LsuMemory",memory)
    text += macro("LsuCounts", [[NAMES[c]+" "+kind,
        *[f'{int(timed[c,"gzu"][kind+str(j)]):,}' for j in range(5)]]
        for kind in ("issue","retire") for c in ("mulflow","paceds")])
    fir = index(data["fir"], "core","opt")
    examples = []
    for opt in OPTS:
        for c in ("mulflow","paceds"):
            r = flow[opt,"fir"] if c=="mulflow" else fir[c,opt]
            examples.append([opt.upper(),NAMES[c],f'{int(r["cycles"]):,}',
                             f'{int(r["kernel_retired"]):,}',f'{int(r["kernel_cycles"]):,}',
                             f'{cost(c,r["cycles"])*1000:.3f}',
                             f'{cost(c,r["kernel_cycles"])*1000:.3f}'])
    text += macro("LsuFir",examples)
    b, = data["bound"]
    text += macro("LsuBounds", [[str(a),str(l),str(m),f"{int(b[col]):,}",
            f'{int(b["retired"])/int(b[col]):.4f}'] for a,l,m,col in
            [(4,5,5,"alu4_load5"),(4,0,5,"alu4_load0"),(2,5,5,"alu2_load5"),
             (2,2,5,"alu2_load2"),(1,1,1,"unit")]])
    for opt in OPTS:
        name = "LsuPrograms" + ("One" if opt=="o1" else "Three")
        groups = []
        for (o,n),ref in flow.items():
            if o != opt:
                continue
            prior_time = cost("mulflow",ref["cycles"])
            current = runs["paceds",o,n]
            ticks = int(current["cycles"])
            revised = cost("paceds",ticks)
            groups.append([n.replace("_",r"\_"), f'{int(ref["cycles"]):,}', f'{ticks:,}',
                           f'{int(current["retired"])/ticks:.3f}',
                           f'{100*int(current["ramCommitted"])/int(current["loads"]):.1f}',
                           f'{prior_time/revised:.3f}'])
        text += macro(name,groups)
    return {PATH+"panels.tex":text, PATH+"times.csv":csv_text(times),
            PATH+"totals.csv":csv_text(totals), PATH+"timer.csv":csv_text(timed_rows)}
