"""Verify the timer, issue and retirement accounting before typesetting it."""
from decimal import Decimal as D
import re

from lsu_tables import index
from packed64.collect import BASE, CASES, FEATURES, PRESETS, features
from weighting_tables import macro, require, rows

def read():
    data = {name:rows(f"packed64/{name}.csv") for name in
            ("manifest","observed","timing","depth","integer","products","fir","ports",
             "probes","memory","direction","path","hashed","links")}
    for name in ("lineage","prefix","prefix_runs","rejected","regeneration","revisions"):
        data[name] = rows("packed64/"+name+".csv")
    data["refs"] = [r for r in rows("coremark/references.csv") if r["key"] in CASES]
    for field in ("observed","timing","products","fir","integer"):
        data[field] += [r for r in rows(f"rejoin64/{field}.csv")
                        if r["name" if field=="timing" else "core"] == BASE]
    return data


def histogram(r, prefix, clocks, expected=None):
    h = [int(r[prefix+str(i)]) for i in range(5)]
    require(min(h)>=0 and sum(h)==clocks, prefix+" clocks")
    value = sum(i*n for i,n in enumerate(h))
    if expected is not None:
        require(value == expected, prefix+" count")
    return value


def same(a, b, keys):
    for key in keys.split():
        require(a[key] == b[key], "mismatched "+key)


def check_prefix(d):
    r, = ({k:int(v) for k,v in p.items()} for p in d["prefix"])
    clocks = r["last"] - r["first"] + 1
    require((r["begin"],r["end"],clocks) == (11291,600003,250561), "prefix interval")
    require(r["slots"] == 4*clocks, "prefix width")
    bounded = index(d["prefix_runs"],"core")
    for core in ("flight64","harp64","turn64","span64"):
        m = {k:int(v) for k,v in bounded[core,].items() if k!="core"}
        require((m["begin"],m["end"],m["retired"])==(11291,600003,588712) and
                m["last"]-m["first"]+1==m["clocks"] and
                m["retired"] <= m["grants"] <= m["clocks"]*4 and
                (m["linked"]>0)==(core=="span64"), "prefix coverage")
        if core=="harp64":
            require(all(m[k]==r[k] for k in ("first","last","redirects","grants")),
                    "prefix correspondence")
    for terms in ("noSupply noCredits ticketLimit cutFront dispatch",
                  "issueVacancy issueOperands issuePorts issueReplay issueCut grants"):
        require(sum(r[k] for k in terms.split())==r["slots"], "prefix slot budget")
    require(0 <= r["oneCredit"]+r["rob"] <= r["almostFull"] <= clocks, "free credits")
    histogram(r,"issue",clocks,r["grants"])
    histogram(r,"retire",clocks,r["end"]-r["begin"])
    histogram(r,"dispatch",clocks,r["dispatch"])
    ready = histogram(r, "ready", clocks)
    require(4*clocks-ready == r["issueVacancy"]+r["issueOperands"], "prefix readiness")
    ledger = index(d["lineage"],"symbol","near_full","pending")
    require(all(x in ("0","1") and y in ("0","1") and int(item["slots"])>0
                for (_,x,y),item in ledger.items()), "lineage grouping")
    require(sum(int(x["slots"]) for x in ledger.values())==r["issueOperands"],
            "lineage total")
    busy = [(name,int(item["slots"])) for (name,full,_),item in ledger.items() if full=="1"]
    require(sum(n for _,n in busy)==180283 and
            sum(n for name,n in busy if name in ("crc16","crcu32"))==145852, "near-full roots")


def verify_sources(d):
    earlier = index(d["observed"],"core","key")
    timing = index(d["timing"],"name")
    emitted = index(d["regeneration"],"core")
    revisions = index(d["revisions"],"core")
    require(len(emitted)==len(PRESETS) and len(revisions)==len(PRESETS)-1, "revision coverage")
    for c in PRESETS:
        e = emitted[c,]
        require(e["measured"] == timing[c,]["rtl_manifest_sha256"], "measured source")
        require(e["status"] in ("identical","renamed","distinct") and
                (e["measured"]==e["current"])==(e["status"]=="identical"),
                "regeneration class")
        if c == BASE:
            continue
        r = revisions[c,]
        require(r["scala"]=="2" and r["spike"]==r["wait"]=="44", "gate coverage")
        require(all(re.fullmatch("[a-f0-9]{40}",r[k]) for k in ("base","head","merge")), "review heads")
        require(re.fullmatch("https://github.com/Ypologist/KryptoNyte/pull/[0-9]+",r["pr"]), "review link")
    failed = index(d["rejected"],"key")
    require(len(failed)==len(CASES), "failed control")
    for key in CASES:
        r = failed[key,]
        same(r,earlier[BASE,key],"image trace retired")
        require(r["classification"]=="rejected" and r["core"] not in PRESETS and
                D(r["r2r"])>0 and int(r["total"])>=int(r["cycles"])>0, "rejected trial")


def check(d, cores=PRESETS, *, manifest=features):
    if cores == PRESETS:
        check_prefix(d)
        verify_sources(d)
    manifests = index(d["manifest"], "core")
    paths = index(d["depth"],"core")
    times = index(d["timing"], "name")
    metrics = index(d["observed"], "core", "key")
    reference = index(d["refs"], "key")
    programs = index(d["products"], "core", "name")
    filters = index(d["fir"], "core", "opt")
    alu = index(d["integer"], "core", "kind", "count")
    fixtures = index(d["memory"], "core","wait","region")
    probes = index(d["probes"],"core","test","wait","region")
    ports = index(d["ports"], "core", "opt")
    n = len(cores)
    require(len(manifests)==n-1 and len(times)==n and len(metrics)==2*n, "preset coverage")
    require(len(programs)==6*n and len(filters)==2*n and len(alu)==3*n, "kernel coverage")
    require(len(probes)==24*(n-1) and len(ports)==2*(n-1), "port coverage")
    for c in cores:
        t = times[c,]
        require(D(t["overall"]) == max(D(t[k]) for k in
                ("r2r","inputs","outputs","through")), "interface limit")
        # Distinct OpenSTA conversions of arrival, setup and slack at
        # several ns can differ by a fraction of a femtosecond. Keep
        # the slack-derived period and check the displayed decomposition.
        tolerance = D(".0002") + D(t["r2r"])/D(2**23)
        require(abs(sum(D(t[k]) for k in ("clk_q","logic","setup")) - D(t["r2r"])) <= tolerance,
                "setup budget")
        require(D(t["r2r"])>0 and D(t["um2"])>0 and int(t["flops"])>0, "map")
        for field in ("rtl_manifest_sha256", "netlist_sha256"):
            require(bool(re.fullmatch("[0-9a-f]{64}",t[field])),"map digest")
        if c != BASE:
            path = paths[c,]
            require(0 < int(path["fanout"]) <= int(t["peak_fanout"])
                    and 0 < D(path["max_arc_ps"]) < D(t["logic"])
                    and int(path["arcs"])*D(path["max_arc_ps"]) >= D(t["logic"])
                    and re.fullmatch("[0-9a-f]{64}",path["sha256"]), "register arc budget")
            m = manifests[c,]
            require(all(m[k]==str(v) for k,v in manifest(c).items()), "manifest "+c)
            for field in ("revision","gate"):
                require(bool(re.fullmatch("[0-9a-f]{40}",m[field])), "source revision")
        for key in CASES:
            r = metrics[c,key]
            ref = reference[key,]
            same(r,metrics[BASE,key],"image trace begin end retired controls conditional loads stores products")
            same(r,ref,"image begin end")
            require(ref["arch"]=="rv32i_zmmul" and ref["flags"]=="-O3 -funroll-loops"
                    and ref["version"]=="riscv64-unknown-elf-gcc (14.2.0+19) 14.2.0"
                    and ref["retired"]==r["whole_retired"], "fixed reference")
            # Native seed, list, matrix, state and final checks from the two GU runs.
            crcs = {"gzu": (0xe9f5,0xe714,0x1fd7,0x8e3a,0x988c),
                    "gzu-validation": (0x18f2,0xe3c1,0x0747,0x8d84,0x844d)}
            require(tuple(int(ref[k]) for k in
                    ("seedcrc","crclist","crcmatrix","crcstate","crcfinal")) == crcs[key],
                    "native checksums")
            clocks, count = int(r["cycles"]),int(r["retired"])
            require(count==int(r["end"])-int(r["begin"]) and
                    int(r["total"])>=int(r["last"])>=clocks==int(r["last"])-int(r["first"])+1,
                    "timer boundaries")
            histogram(r,"retire",clocks,count)
            grants = histogram(r,"issue",clocks,int(r["grants"]))
            require(sum(int(r["idle"+str(i)]) for i in range(6))==int(r["retire0"]), "idle clocks")
            require(int(r["issue0"])==int(r["none"])+int(r["noPending"]), "empty issue")
            if c != BASE:
                supplies = histogram(r,"ready",clocks)
                dispatched = histogram(r,"dispatch",clocks,int(r["dispatch"]))
                if m["logic"] == "1":
                    require(0 < int(r["linked"]) <= grants//2, "companion grants")
                else:
                    require(int(r["linked"]) == 0, "absent companion")
                require(0<=grants<=supplies<=int(r["ready"]) and dispatched>=count-128,
                        "capped candidate counts")
                require(int(r["rob"])==int(r["fullRows"]) and int(r["prf"])==0 and
                        int(r["live"])<=clocks*int(m["rob"]),"credits")
                require(int(r["stores"]) <= int(r["memEnd"]) <= int(r["stores"])+int(r["loads"]),
                        "binding traffic")
                # Memory event counters include the outside slots on either
                # clipped edge. Only timed ISA slots count in loads and stores.
                outside = int(r["early"])+int(r["memEnd"])-int(r["stores"])-int(r["loads"])
                require(0 <= outside <= 3*int(r["split"]) <= 6, "boundary memory traffic")
                require(0<int(r["pairs"])<=min(int(r["primary"]),int(r["second"])) and
                        int(r["early"])<=int(r["primary"])+int(r["second"])+128, "two real ports")
        for kind,size in (("independent","32768"),("independent","4096"),("dependent","64")):
            r = alu[c,kind,size]
            same(r,alu[BASE,kind,size],"image_sha256 trace_sha256 retired")
            if kind == "independent":
                require(4*int(r["longest4"])==int(size), "independent ADDI rate")
        for name in ("mul","halves","mul-add","recurrence","fir-taps","fir-sliding"):
            r = programs[c,name]
            b = programs[BASE,name]
            same(r,b,"image_sha256 trace_sha256 products kernel_retired program_retired checked_outputs")
            span = int(r["retirement_span"])
            histogram(r,"retire",span,int(r["kernel_retired"]))
            if name in ("mul","halves"):
                require(int(r["grant4"])==1024 and int(r["grant_span"])==(1025 if c==BASE else 1024),"four product grants")
            elif name == "recurrence":
                require(int(r["grant_span"])==20476, "recurrence")
            elif name.startswith("fir-"):
                require(span <= int(b["retirement_span"]),"assembly filter gate")
        for opt in ("o1","o3"):
            r = filters[c,opt]
            same(r,filters[BASE,opt],"image trace kernel_retired kernel_mul kernel_branches whole_retired")
            require(int(r["verified_outputs"])==1024 and int(r["kernel_mul"])==4096
                    and int(r["kernel_end"])-int(r["kernel_start_exclusive"])==int(r["kernel_cycles"]),
                    "compiled filter interval")
            if c!=BASE:
                require(ports[c,opt]["clocks"]==r["kernel_cycles"],"compiled interval counters")
        if c == BASE:
            continue
        for delay in ("0","6","19"):
            for region in ("independent_loads","dependent_loads","load_use","independent_alu"):
                r = fixtures[c,delay,region]
                require(int(r["instructions"])==(256 if region=="load_use" else 128), "LSU coverage")
                if delay=="0" and region=="dependent_loads":
                    # One crossing into this region can still encounter the
                    # preceding store sequence. Verify it rather than omitting it.
                    expected = m["loadGap"]+"x127"
                    if m["pooled"]=="1" and m.get("registeredRead")!="1":
                        expected = {"1":"1x126 7x1","2":"2x126 6x1"}[m["loadGap"]]
                    require(r["gaps"]==expected, "load recurrence")
                if delay=="0" and region=="load_use":
                    require(r["gaps"]==m["loadGap"]+"x128", "load to consumer")
            for trial in ("isolated","cumulative"):
                for region in ("integer","even","striped","cluster"):
                    p = probes[c,trial,delay,region]
                    require(int(p["count"])==128, "probe length")
                    if region == "integer":
                        require(int(p["grant_span"])==128, "one-clock ALU")
                    else:
                        require(sum(int(p[k]) for k in ("accepted","denied","excess"))==128, "port balance")
                        if trial=="isolated" and delay=="0" and c!="ribbon64":
                            require(int(p["accepted"])==128 and int(p["dual"])>=63,"sustained paired reads")
    for key in CASES:
        p = [v for v in d["path"] if v["key"]==key]
        table = index(p,"window","stores","gap","banks","stop_at_taken","stop_at_store")
        link = [v for v in d["links"] if v["key"]==key]
        choices = index(link,"stop_at_taken","policy")
        require(len(choices)==8, "lane policies")
        for front in ("0","1"):
            for policy in ("0","1","2","3"):
                rec = choices[front,policy]
                require(rec["retired"]==metrics[BASE,key]["retired"] and
                        rec["window"]=="64" and rec["gap"]=="1" and rec["banks"]=="0" and
                        0 <= int(rec["linked"]) <= int(rec["clocks"]) and
                        (int(rec["linked"])==0)==(policy=="0") and
                        4*int(rec["clocks"])>=int(rec["retired"]), "linked opportunity")
        same(choices["0","0"],table["64","8","1","0","0","0"], "retired clocks")
        dirs = [v for v in d["direction"] if v["key"]==key]
        compact = [v for v in d["hashed"] if v["key"]==key]
        require(len(index(compact,"rows","bits","fold","scheme"))==80,"folded controls")
        require(len(table)==10 and len(index(dirs,"rows","bits","fold","gshare"))==75,"sensitivity controls")
        require(all(v["retired"]==metrics[BASE,key]["retired"] and
                    4*int(v["clocks"])>=int(v["retired"]) for v in p), "model retirement")
        require(all(v["branches"]==metrics[BASE,key]["conditional"] and
                    0<int(v["miss"])<int(v["branches"]) for v in dirs+compact), "direction cohort")


def execution_times(d, cores):
    obs = index(d["observed"],"core","key")
    clock = index(d["timing"],"name")
    product = index(d["products"],"core","name")
    fir = index(d["fir"],"core","opt")
    times, rows_by_case = [], {}
    for c in cores:
        t = clock[c,]
        for key in CASES + ("mul","fir-taps","fir-sliding","o1","o3"):
            if key in CASES:
                r = obs[c,key]
                cols = "retired cycles whole_retired total"
            elif key.startswith("o"):
                r = fir[c,key]
                cols = "kernel_retired kernel_cycles whole_retired cycles"
            else:
                r = product[c,key]
                cols = "kernel_retired retirement_span program_retired cycles"
            n, cycles, whole, total = (D(r[k]) for k in cols.split())
            delay = cycles*D(t["r2r"])/D(1e9)
            row = dict(core=c, case=key, retired=n, cycles=cycles, ipc=f"{n/cycles:.9f}",
                       r2r_ps=t["r2r"],all_ps=t["overall"], estimated_ms=delay,
                       all_ms=cycles*D(t["overall"])/D(1e9),
                       whole_retired=whole,whole_cycles=total,
                       whole_estimated_ms=total*D(t["r2r"])/D(1e9),
                       speedup=f'{D(rows_by_case[BASE,key]["estimated_ms"])/delay:.8f}' if c!=BASE else "1.00000000")
            times.append(row)
            rows_by_case[c,key]=row

    return times, rows_by_case


def render(d, csv_text):
    check(d)
    obs = index(d["observed"],"core","key")
    clock = index(d["timing"],"name")
    times, rows_by_case = execution_times(d, PRESETS)

    def label(c):
        return c[0].upper()+c[1:]

    def fmt(x):
        return f"{D(x)/1000000:.3f}"

    def run(c):
        g,v = (rows_by_case[c,k] for k in CASES)
        return [label(c), str(g["cycles"]), f'{D(g["ipc"]):.4f}',str(v["cycles"]), f'{D(v["ipc"]):.4f}',
                f'{D(g["r2r_ps"]):.1f}', f'{D(clock[c,]["um2"])/1000:.2f}']

    def summary(c):
        g = rows_by_case[c,CASES[0]]
        return [label(c), f'{D(1e6)/D(g["r2r_ps"]):.1f}',f'{D(1e6)/D(g["all_ps"]):.1f}',
                f'{D(g["ipc"]):.3f}', f'{D(g["estimated_ms"]):.3f}',f'{D(g["speedup"]):.3f}'] + [
                f'{1000*D(rows_by_case[c,k]["estimated_ms"]):.3f}' for k in ("fir-taps","o1","o3")]

    def slots(c):
        r = obs[c,CASES[0]]
        clocks = int(r["cycles"])
        ceiling = histogram(r,"ready",clocks)
        attempts = int(r["grants"])
        return [label(c), f'{D(r["live"])/clocks:.1f}', f'{100*D(r["rob"])/clocks:.1f}',
                fmt(4*clocks-ceiling), fmt(ceiling-attempts), fmt(attempts-int(r["retired"])),
                fmt(r["retire0"]), fmt(r["memEnd"])]

    def effect(c):
        parent = FEATURES[c][0]
        key = CASES[0]
        before, after = [rows_by_case[x,key] for x in (parent,c)]
        saved = int(before["cycles"]) - int(after["cycles"])
        delta = D(before["estimated_ms"]) - D(after["estimated_ms"])
        r = obs[c,key]
        return [label(parent), label(c), f'{int(r["redirects"]):,}',
                f'{int(r["linked"]):,}', f'{saved:+,}', f'{delta:+.3f}']

    panels = macro("PackedRuns",[run(c) for c in PRESETS])
    panels += macro("PackedEffects", [effect(c) for c in PRESETS[1:]])
    panels += macro("PackedBudgets", [
        [label(c)] + [f'{D(clock[c,][k]):.1f}' for k in
                       ("control","rename","issue","writeback","r2r","overall")]
        for c in PRESETS])
    panels += macro("PackedSlots",[slots(c) for c in PRESETS[1:]])
    panels += macro("PackedSummary",[summary(c) for c in PRESETS])
    panels += macro("PackedFilter", [[label(c)]+[str(rows_by_case[c,k]["cycles"]) for k in
                     ("mul","fir-taps","fir-sliding","o1","o3")]+
                     [str(rows_by_case[c,k]["whole_cycles"]) for k in ("o1","o3")] for c in PRESETS])
    return {"packed64/times.csv":csv_text(times),"packed64/panels.tex":panels}
