"""Check the DeepNyte GU campaign against the archived Pulse64 receipts."""
from decimal import Decimal as D
from carry64_tables import histogram, SCHEDULES
from lsu_tables import index
from stride64.collect import PRESETS, CASES
from weighting_tables import macro, require, rows, total

BASE = PRESETS[0]
OPT = ("o1", "o3")


def read():
    d = {k:rows("stride64/"+k+".csv") for k in
         ("issue", "functions", "hot", "linked", "direction", "bounds", "manifest", "retire", "floor", "seeds", "intervals", "regeneration")}
    for k in ("observed", "probes", "memory", "ports", "fir", "products", "timing", "integer"):
        key = "name" if k == "timing" else "core"
        control = [r for r in rows("carry64/"+k+".csv") if r[key] == BASE]
        d[k] = control + rows("stride64/"+k+".csv")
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
    references = index(d["refs"], "key")
    cores = {(c,) for c in PRESETS}
    require(set(timing) == set(features) == set(issue) == cores, "missing configuration")
    for collection,n in ((gu,2),(fir,2),(ports,2),(products,6),(alu,3),(probes,24),(memory,12)):
        require(len(collection) == n*len(cores), "missing or extra trials")
    for c in PRESETS:
        a, m = timing[c,], features[c,]
        require(all(m[k] == features[BASE,][k] for k in
                    "width rob prf multipliers stages turnover alu ras steer reads sq".split())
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
                    and int(r["split"]) == 0, "GU timer boundaries")
            histogram(r,"issue",t,int(r["grants"]))
            histogram(r,"retire",t,n)
            require(int(r["issue0"]) == int(r["none"])+int(r["noPending"]) and
                    int(r["retire0"]) == sum(int(r["idle"+str(i)]) for i in range(6)), "idle buckets")
            require(min(int(r["whole_"+k]) for k in ("earlyUsed","rasHit","simultaneous","ramCommitted"))>0,
                    "inactive control or memory feature")

        # Each issue slot is charged once. A ready bank can still lose a
        # port, and split store grants can issue without a ready whole slot.
        r, s = gu[c,CASES[0]], issue[c,]
        require(int(r["grants"])+sum(int(s[k]) for k in ("redirect","vacant","unavailable","denied"))
                == 4*int(r["cycles"]), "lost issue slot")
        require(sum(int(s["ready"+str(i)]) for i in range(5)) == int(r["cycles"]), "bank occupancy")
        functions = [v for v in d["functions"] if v["core"] == c]
        index(functions,"name")
        require(all(int(v["lead"])+int(v["empty"]) == int(v["clocks"]) and
                    sum(int(v[f]) for f in ["d"+str(i) for i in range(8)]+["d8plus"]) == int(v["loadEdges"])
                    for v in functions), "PC attribution")
        for field, key in (("retired","retired"),("grants","grants"),("redirect","redirects"),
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
            if c == "spark64":
                require(v["kernel_cycles"] == old["kernel_cycles"], "Spark64 filter gate")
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
    require(memory["spark64","0","dependent_loads"]["gaps"] == "2x126 21x1",
            "Spark64 confirmed pointer grants")
    require(total(d["linked"], "retired") == 27853338 and total(d["linked"], "load_chain") == 2227188,
            "linked image dependencies")
    require(all(int(v["retired"]) == 27853338 and 0 < int(v["cycles"]) for v in d["bounds"]),
            "different modeled stream")
    require(len(d["bounds"]) == 56, "supply, assignment and capacity matrix")
    keys = index(d["bounds"],"supply","issue","capacity_unit","capacity","load_gap")
    for supply in ("continuous", "packet"):
        for policy in ("banked", "pooled"):
            for unit,sizes in (("instruction_slots", (64,128,256)),("packet_rows",(16,32,64))):
                if supply == "continuous" and unit == "packet_rows":
                    continue
                for n in sizes:
                    if unit == "instruction_slots" and n != 64 and ((supply=="packet") != (policy=="banked")):
                        continue
                    for gap in "2345":
                        require((supply,policy,unit,str(n),gap) in keys, "missing replay row")
    jumps = index(d["retire"],"rule")
    for rule in ("width","packet","terminal"):
        r = jumps[rule,]
        bins = [int(r[x]) for x in ("one","two","three","four")]
        require(sum(bins) == int(r["groups"]) and sum((i+1)*n for i,n in enumerate(bins))
                == int(r["retired"]) == 27853338, "retirement cut")
    limits = index(d["floor"],"rule","window","pointer","other")
    require(len(limits) == 39 and all(r["retired"]=="27853338" for r in d["floor"]),
            "relaxation coverage")
    for w in ("64","128","256"):
        for g in "2345":
            a,b,e = [int(limits[k,w,g,g]["floor_clocks"]) for k in ("slots","rows","bubble")]
            require(0 < a <= b <= e, "relaxation order")
        require(int(limits["selective",w,"2","5"]["floor_clocks"]) >=
                int(limits["bubble",w,"2","2"]["floor_clocks"]), "load consumer rules")
    counter = index(d["direction"],"type","pc_entries","history")
    seeds = index(d["seeds"],"program")
    require(len(counter) == 75 and counter["local","256","2"]["misses"] ==
            seeds["gzu",]["initial_N"], "direction replay mismatch")
    require(counter["local","64","0"]["misses"] == gu[BASE,CASES[0]]["redirects"],
            "control mismatch")
    verified = index(d["regeneration"], "core")
    intervals = index(d["intervals"], "core","opt")
    for c in PRESETS:
        a = verified[c,]
        require(a["measured"] == timing[c,]["rtl_manifest_sha256"] and a["bijection"] == "True"
                and (a["current"] == a["measured"]) == (int(a["renames"]) == 0),
                "unverified regeneration")
        if c != BASE:
            for k in OPT:
                v = intervals[c,k]
                require(v["min_product"]=="8" and v["min_taps"]=="6" and v["same"]=="0"
                        and (int(v["next"])>0) == (c=="glide64") and
                        int(v["next"])+int(v["second"])<=int(v["stores"]), "interval probe")
    return timing, gu, fir, products


def render(d, csv_text):
    clock, timer, fir, products = check(d)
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
        return [c.capitalize(),f'{10**6/D(a["r2r"]):.1f}', f'{10**6/D(a["overall"]):.1f}',
                f'{D(t[c,"gzu"]["ipc"]):.3f}',f'{t[c,"gzu"]["estimated_ms"]:.3f}',
                f'{D(t[c,"gzu"]["speedup"]):.3f}'] + [
                    f'{t[c,k]["estimated_ms"]*1000:.3f}' for k in ("fir-taps","o1","o3")]

    def arith(c):
        return [c.capitalize()] + [num(t[c,k]["cycles"]) for k in labels[2:]] + [
            f'{t[c,"o3"]["estimated_ms"]*1000:.3f}']

    def hardware(c):
        a = clock[c,]
        return [c.capitalize(),num(a["cells"]),f'{D(a["um2"]):,.1f}'] + [
            f'{D(a[k]):,.2f}' for k in ("issue","writeback","r2r","overall")]

    def losses(c):
        r = timer[c,"gzu"]
        return [c.capitalize(),num(r["redirects"])] + [f'{D(r[k])/10**6:.3f}' for k in
                ("idle0","idle4","idle5","retire0","rob","issue0")]

    def estimates():
        tests = index(d["bounds"],"capacity_unit","capacity","supply","issue","load_gap")
        out = []
        for unit,n in [("instruction_slots","64"),("packet_rows","16"),
                       ("packet_rows","32"),("packet_rows","64")]:
            for supply in (("packet","continuous") if unit == "instruction_slots" else ("packet",)):
                for policy in ("banked","pooled"):
                    line = [n+(" slots" if unit == "instruction_slots" else " rows"),
                            "packet" if supply=="packet" else "continuous", policy]
                    for gap in "5432":
                        r = tests[unit,n,supply,policy,gap]
                        line.append(f'{D(r["retired"])/D(r["cycles"]):.3f}')
                    out.append(line)
        return out

    panels = "% Derived from GU, FIR and path-replay receipts by stride64_tables.py.\n"
    panels += macro("StrideGU", [[c.capitalize(),*triplet(c,CASES[0]),*triplet(c,CASES[1])]
                                 for c in PRESETS])
    for name,fn in (("StrideRegressions",arith),("StridePhysical",hardware),
                    ("StrideLosses",losses),("StrideSummary",summary)):
        panels += macro(name, [fn(c) for c in PRESETS])
    panels += macro("StrideBounds", estimates())
    floors = index(d["floor"], "rule","window","pointer","other")
    def floor_row(n):
        line = [n]
        for k in ("slots", "rows", "bubble", "selective"):
            v = floors[k,n,"2","5" if k=="selective" else "2"]
            line.append(f'{D(v["retired"])/D(v["floor_clocks"]):.3f}')
        return line
    panels += macro("StrideLimits", [floor_row(n) for n in ("64","128","256")])
    return {"stride64/times.csv":csv_text(times), "stride64/panels.tex":panels}
