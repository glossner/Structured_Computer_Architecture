"""Check the DeepNyte GU campaign against the archived Spark64 receipts."""
from decimal import Decimal as D
from carry64_tables import histogram, SCHEDULES
from lsu_tables import index
from rejoin64.collect import BASE, PRESETS, CASES, PARENTS
from weighting_tables import macro, require, rows, total

OPT = ("o1", "o3")


def read():
    d = {k: rows("rejoin64/"+k+".csv") for k in ("schedule","floor","events","regeneration","intervals","sensitivity","revisions")}
    for k in ("manifest","issue","functions","observed","probes","memory","ports","fir",
              "products","timing","integer"):
        key = "name" if k == "timing" else "core"
        control = [r for r in rows("stride64/"+k+".csv") if r[key] == BASE]
        d[k] = control + rows("rejoin64/"+k+".csv")
    d["hot"] = rows("rejoin64/hot.csv")
    d["previous"] = rows("stride64/floor.csv")
    d["refs"] = rows("coremark/references.csv")
    return d


def check(d):
    timing = index(d["timing"], "name")
    features = index(d["manifest"], "core")
    gu = index(d["observed"], "core", "key")
    ports = index(d["ports"], "core", "opt")
    fir = index(d["fir"], "core", "opt")
    alu = index(d["integer"], "core", "kind", "count")
    products = index(d["products"], "core", "name")
    probes = index(d["probes"], "core", "test", "wait", "region")
    memory = index(d["memory"], "core", "wait", "region")
    issue = index(d["issue"], "core")
    events = index(d["events"], "core", "key")
    references = index(d["refs"], "key")
    cores = {(c,) for c in PRESETS}
    require(set(timing) == set(features) == set(issue) == cores, "missing configuration")
    for collection,n in ((gu,2),(fir,2),(ports,2),(products,6),(alu,3),(probes,24),(memory,12)):
        require(len(collection) == n*len(cores), "missing or extra trials")
    for c in PRESETS:
        a, m = timing[c,], features[c,]
        if c != BASE:
            parent, flags = PARENTS[c]
            require((m["parent"],m["adds"]) == (parent,flags) and len(m["gate"])==40, "preset")
            for key in "checkpoint stagedCut splice intRetry resume serviceTurn targetFetch spareRead prepareTurn".split():
                switch = dict(intRetry="leadInteger",resume="resumeSuffix").get(key,key)
                inherited = features[parent,].get(key,"0")
                require(m[key] == ("1" if switch in flags.split() else inherited), "feature "+key)
        require(all(m[k] == features[BASE,][k] for k in
                    "width rob prf multipliers stages turnover alu ras steer reads sq direction wake split warm predecode".split())
                and len(m["revision"]) == 40, "inherited features")
        require(D(a["overall"]) == max(D(a[k]) for k in ("r2r","inputs","outputs","through"))
                and D(a["um2"]) > 0 and a["electrical"] == "0", "map boundary")
        require(abs(sum(D(a[k]) for k in ("clk_q","logic","setup"))-D(a["r2r"])) <= D("0.0002"),
                "unbalanced delay accounting")
        for key in CASES:
            r, old, ref = gu[c,key], gu[BASE,key], references[key,]
            require(all(r[k] == old[k] for k in ("image","trace","retired","begin","end",
                        "controls","conditional","loads","stores","products","whole_retired"))
                    and r["image"] == ref["image"] and r["whole_retired"] == ref["retired"],
                    "GU instruction, binary or timer drift")
            n, t = int(r["retired"]), int(r["cycles"])
            require(n == int(r["end"])-int(r["begin"]) and
                    int(r["last"])-int(r["first"])+1 == t <= int(r["total"])
                    and 0 <= int(r["split"]) <= 2, "GU timer boundaries")
            histogram(r,"issue",t,int(r["grants"]))
            histogram(r,"retire",t,n)
            require(int(r["issue0"]) == int(r["none"])+int(r["noPending"]) and
                    int(r["retire0"]) == sum(int(r["idle"+str(i)]) for i in range(6)), "idle buckets")
            require(min(int(r["whole_"+k]) for k in ("rasHit","simultaneous","ramCommitted"))>0,
                    "inactive control or memory feature")

            if c != BASE:
                e = events[c,key]
                arms, kept, late = (int(e["whole_"+f]) for f in ("repairs","surviving","late"))
                require(kept <= arms and arms + late == int(r["whole_redirects"]) and
                        kept + late == int(r["whole_branchMiss"]) + int(r["whole_jalrMiss"]) and
                        (kept > 0) == bool(int(m["checkpoint"])), "repair ownership")
                n, slots, two = (int(e[k]) for k in ("crossings","borrowed","pairs"))
                require(0 <= two <= n <= slots <= 3*n and
                        bool(n) == bool(int(m["splice"])), "adjacent retirement")
                require(0 <= int(e["committed"]) <= kept+late, "retired misses")
        # Each issue slot is charged once. A ready bank can still lose a
        # port, and split store grants can issue without a ready whole slot.
        r, s = gu[c,CASES[0]], issue[c,]
        require(int(r["grants"])+sum(int(s[k]) for k in ("redirect","vacant","unavailable","denied"))
                == 4*int(r["cycles"]), "lost issue slot")
        require(sum(int(s["ready"+str(i)]) for i in range(5)) == int(r["cycles"]), "bank occupancy")
        functions = [v for v in d["functions"] if v["core"] == c]
        index(functions,"name")
        if c != BASE:
            require(total(functions,"redirect")==int(events[c,CASES[0]]["committed"]), "committed miss PCs")
        require(all(int(v["lead"])+int(v["empty"]) == int(v["clocks"]) and
                    sum(int(v[f]) for f in ["d"+str(i) for i in range(8)]+["d8plus"]) == int(v["loadEdges"])
                    for v in functions), "PC attribution")
        for field, key in (("retired","retired"),("grants","grants"),
                           ("load","loads"),("store","stores"),("branch","conditional"),
                           ("product","products"),("empty","retire0"),("clocks","cycles")):
            require(total(functions,field) == int(r[key]), "mismatched PC totals "+field)

        for kind, count in (("dependent","64"),("independent","32768"),("independent","4096")):
            v, old = alu[c,kind,count], alu[BASE,kind,count]
            require(all(v[k] == old[k] for k in ("image_sha256","trace_sha256","retired")), "ADDI stream")
            histogram(v,"group",int(v["cycles"]),int(v["retired"]))
            if kind == "independent":
                require(int(v["longest4"])*4 == int(count), "ADDI throughput")
        for name in SCHEDULES:
            v, old = products[c,name], products[BASE,name]
            require(all(v[k] == old[k] for k in ("image_sha256","trace_sha256","program_retired",
                        "kernel_retired","products","checked_outputs","units")), "product stream")
            histogram(v, "grant", int(v["grant_span"]), int(v["products"]))
            for k in ("issue","retire"):
                span = int(v[k+"_last"])-int(v[k+"_first"])+1
                histogram(v,k,span,int(v["kernel_retired"]))
                if k == "retire":
                    require(span == int(v["retirement_span"]), "product interval")
            if name == "recurrence":
                require(v["adjacent_grant_gaps"] == "5*4095", "multiply recurrence")
            if name in ("fir-taps","fir-sliding","mul"):
                require(v["retirement_span"] == old["retirement_span"], "arithmetic regression")
        for k in OPT:
            v, old, p = fir[c,k], fir[BASE,k], ports[c,k]
            require(all(v[t] == old[t] for t in ("image","trace","whole_retired","kernel_retired",
                        "kernel_mul","kernel_branches","verified_outputs")) and v["verified_outputs"] == "1024",
                    "compiled FIR trace")
            if c != BASE:
                require(v["shared_entry"] in ("0","1") and v["shared_return"] in ("0","1"), "edge flag")
            if c in ("reach64", "shelter64", "pivot64"):
                require(int(v["kernel_cycles"]) <= int(old["kernel_cycles"]), "filter gate")
            require(int(v["kernel_end"])-int(v["kernel_start_exclusive"]) == int(v["kernel_cycles"])
                    and p["clocks"] == v["kernel_cycles"], "compiled FIR timer")
            require(int(p["eligible"]) == sum(int(p[j]) for j in
                    ("successful","unproven","port_load","port_store")), "RAM arbitration")
        for test in ("cumulative","isolated"):
            require(probes[c,test,"0","integer"]["mode"] == "1", "integer recurrence")
        for k in ("even","striped"):
            v = probes[c,"isolated","0",k]
            require(v["grant_span"] == v["dual"] == "64", "lost load bandwidth")
        require(all(int(memory[c,w,"dependent_loads"]["instructions"]) == 128
                    for w in ("0","6","19")), "pointer chain")
    limits = index(d["floor"],"rule","window","other")
    old = index(d["previous"],"rule","window","pointer","other")
    require(len(limits)==30, "floor sweep")
    for n in ("64","128","256"):
        for gap in ("5","2"):
            source = old["selective" if gap=="5" else "bubble",n,"2",gap]
            require(limits["spark",n,gap]["floor_clocks"]==source["floor_clocks"], "regenerated bound")
            vals = [int(limits[k,n,gap]["floor_clocks"]) for k in
                    ("spark","cross","cross_resume","packed","packed_resume")]
            require(vals[0]>=vals[1]>=max(vals[2:4])>=min(vals[2:4])>=vals[4]>0,"relaxation")
    plans = index(d["schedule"],"plan")
    require(len(plans)==19 and all(r["retired"]=="27853338" and
            0 <= int(r["crossings"]) <= int(r["clocks"]) for r in d["schedule"]), "correct path runs")
    require(plans["packet",]["crossings"]=="0" and plans["rotated",]["supply"]=="4", "admission")
    return timing, gu, fir, products


def check_regeneration(d, clock):
    verified = index(d["regeneration"], "core")
    intervals = index(d["intervals"], "core", "opt")
    feature = index(d["manifest"], "core")
    require(set(verified) == set(clock) and len(intervals) == 2*(len(clock)-1),
            "incomplete reproduction")
    for c in PRESETS:
        v = verified[c,]
        require(v["measured"] == clock[c,]["rtl_manifest_sha256"] and v["bijection"] == "True"
                and len(v["current"]) == 64 and int(v["renames"]) >= 0 and
                (v["current"] == v["measured"]) == (int(v["renames"]) == 0),
                "regenerated RTL mismatch")
        if c == BASE:
            continue
        for k in OPT:
            r = intervals[c,k]
            turn = int(feature[c,]["serviceTurn"])
            require((r["min_product"], r["min_taps"], r["stores"], r["same"]) == ("8","6","2052","0")
                    and int(r["next"]) == turn*2052 and int(r["second"]) == (1-turn)*2052,
                    "C filter handoff")


def check_revisions(d):
    rows_by_core = index(d["revisions"], "core")
    controls = index(d["manifest"], "core")
    last = "627722b7df31a523f7b3478923d930c089bce037"
    require(len(rows_by_core) == len(PARENTS), "missing review record")
    for c in PARENTS:
        r = rows_by_core[c,]
        require(r["base"] == last and len(r["merge"]) == len(r["head"]) == 40
                and (r["head"] == controls[c,]["gate"] or c == "pivot64")
                and int(r["scala"]) >= 8 and r["spike"] == r["wait"] == "44", "review lineage")
        last = r["merge"]


def check_retiming(d):
    # Pivot moves the decision boundary. Every functional observation
    # in this particular experiment must match its exact parent.
    for table in ("observed", "events", "issue", "functions", "hot", "ports", "fir", "products"):
        def records(c):
            return [{k:v for k,v in r.items() if k != "core"}
                    for r in d[table] if r["core"] == c]
        old = records("shelter64")
        require(old and old == records("pivot64"), "service-turn mismatch "+table)


def check_sensitivity(d):
    more = index(d["sensitivity"], "key", "ordinary", "plan", "capacity")
    first = index(d["schedule"], "plan")
    control = index(d["refs"], "key")
    require(len(more) == 24, "missing latency trials")
    for k in CASES:
        ref = control[k,]
        for lat in ("5","3","2"):
            for n in ("64","128"):
                for bank in ("rotate","pooled"):
                    a = more[k,lat,bank,n]
                    require(int(a["retired"]) == int(ref["end"]) - int(ref["begin"])
                            and 0 <= int(a["crossings"]) <= int(a["clocks"])
                            and (a["store_gap"],a["supply"],a["cross"]) == ("0","4","2")
                            and int(a["fast_load"]) == (lat=="2")
                            and int(a["pool"]) == (bank=="pooled"), "sensitivity inputs")
    # With pooling, start bank no longer affects selection.
    for bank, n, name in (("rotate","64","rotated"), ("pooled","64","pool"), ("pooled","128","deeper")):
        require(first[name,]["clocks"] == more["gzu","2",bank,n]["clocks"], "overlap schedule")
    return more


def render(d, csv_text):
    clock, timer, fir, products = check(d)
    check_regeneration(d, clock)
    check_revisions(d)
    more = check_sensitivity(d)
    check_retiming(d)
    labels = [*CASES,"mul","fir-taps","fir-sliding",*OPT]
    times = []
    for c in PRESETS:
        a = clock[c,]
        for case in labels:
            if case in CASES:
                r = timer[c,case]
                count, cycles, whole, length = (r[k] for k in ("retired","cycles","whole_retired","total"))
            elif case in OPT:
                r = fir[c,case]
                count, cycles, whole, length = (r[k] for k in
                    ("kernel_retired","kernel_cycles","whole_retired","cycles"))
            else:
                r = products[c,case]
                count, cycles, whole, length = (r[k] for k in
                    ("kernel_retired","retirement_span","program_retired","cycles"))
            # ps converted to ms throughout the CSV. The FIR panels use microseconds.
            def ms(boundary, n):
                return D(a[boundary])*D(n)/10**9
            times.append(dict(core=c, case=case, retired=count, cycles=cycles, ipc=f"{D(count)/D(cycles):.9f}",
                              r2r_ps=a["r2r"], all_ps=a["overall"], estimated_ms=ms("r2r",cycles),
                              all_ms=ms("overall",cycles), whole_retired=whole, whole_cycles=length,
                              whole_estimated_ms=ms("r2r",length)))
    t = index(times,"core","case")
    for r in times:
        ref = t[BASE,r["case"]]
        r["speedup"] = f'{ref["estimated_ms"]/r["estimated_ms"]:.8f}'

    def num(n):
        return f"{int(n):,}"

    def triplet(c,k):
        r = t[c,k]
        return [num(r["cycles"]),f'{D(r["ipc"]):.3f}',f'{r["estimated_ms"]:.3f}']

    def summary(c):
        a = clock[c,]
        r = t[c,"gzu"]
        return [c.capitalize(),f'{10**6/D(a["r2r"]):.1f}',f'{10**6/D(a["overall"]):.1f}',
                f'{D(r["ipc"]):.3f}',f'{r["estimated_ms"]:.3f}',f'{D(r["speedup"]):.3f}'] + [
                    f'{t[c,k]["estimated_ms"]*1000:.3f}' for k in ("fir-taps","o1","o3")]

    def physical(c):
        a=clock[c,]
        return [c.capitalize(), *[f'{D(a[k]):.2f}' for k in ("clk_q","logic","setup","r2r","overall")],
                num(a["cells"]),f'{D(a["um2"]):,.0f}']

    def retire(c):
        r=timer[c,"gzu"]
        crossings = "0" if c==BASE else index(d["events"],"core","key")[c,"gzu"]["crossings"]
        return [c.capitalize(),num(crossings)]+[num(r[k]) for k in ("idle0","idle4","idle5","retire0","retire4")]

    def residual(c):
        r = timer[c,"gzu"]
        f = [a for a in d["functions"] if a["core"] == c]
        active = int(r["cycles"]) - int(r["retire0"])
        return [c.capitalize(), num(active), f'{D(r["retired"])/active:.3f}',
                num(r["rob"]), num(total(f,"d2")), num(total(f,"d8plus"))]

    def slots(c):
        r = index(d["issue"], "core")[c,]
        return [c.capitalize(), num(timer[c,"gzu"]["grants"])] + [
            num(r[k]) for k in ("redirect","vacant","unavailable","denied")]

    def arithmetic(c):
        return [c.capitalize()] + [num(t[c,k]["cycles"]) for k in ("mul","fir-taps","fir-sliding",*OPT)] + [
            num(t[c,k]["whole_cycles"]) for k in OPT]

    panels = "% Rebuilt from the checked GU and FIR records by rejoin64_tables.py.\n"
    for name, fn in (("Summary",summary),("Residual",residual),("Slots",slots),("Physical",physical),("Idle",retire),
                     ("Arith",arithmetic),("GU",lambda c:[c.capitalize(),*triplet(c,CASES[0]),*triplet(c,CASES[1])])):
        panels += macro("Rejoin"+name, [fn(c) for c in PRESETS])
    schedule = index(d["schedule"],"plan")
    selected = [
        ("packet","Packet fetch and retirement"),
        ("splice","Limited crossing"),
        ("wide_row","Limited crossing, twice the rows"),
        ("pooled_only","Limited crossing, pooled grants"),
        ("turn_only","Limited crossing, no fetch bubble"),
        ("rapid","Limited crossing, fast loads"),
        ("turn_both","Combined, 16 rows"),
        ("turn_pool","Combined, 16 rows, pooled grants"),
        ("packed","Continuous, 64 slots, fixed banks"),
        ("rotated","Continuous, 64 slots, rotating banks"),
        ("pool","Continuous, 64 slots, pooled grants"),
        ("deeper","Continuous, 128 slots, pooled grants")]
    panels += macro("RejoinSchedule", [[label, num(schedule[k,]["clocks"]),
                           f'{D(schedule[k,]["retired"])/D(schedule[k,]["clocks"]):.3f}']
                          for k,label in selected])
    def ipc(r):
        return f'{D(r["retired"])/D(r["clocks"]):.3f}'

    panels += macro("RejoinSensitivity", [
        [n, lat] + [ipc(more[k,lat,bank,n]) for k in CASES for bank in ("rotate","pooled")]
        for n in ("64","128") for lat in ("5","3","2")])
    return {"rejoin64/times.csv":csv_text(times), "rejoin64/panels.tex":panels}
