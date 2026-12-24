"""Regenerate the comparison of equal work across RV32I and Zmmul."""
import csv
from pathlib import Path
from statistics import geometric_mean

from window_tables import compare_windows, render_window
from audit_tables import close, tex
from call_tables import paths
from retirement_tables import index, text

HERE = Path(__file__).resolve().parent / "products"
TAGS = {"i": "drain", "one": "d7mul", "lane1": "mul4a", "lane2": "mul4b",
        "lane3": "mul4", "flow": "mulflow", "pair": "muladd",
        "flow64": "flow64", "pair64": "pair64"}
LABELS = {"i": "Software", "one": "Shared", "four": "C", "flow": "Flow", "pair": "Pair",
          "flow64": "Flow64", "pair64": "Pair64"}
CONFIG = dict(i="i", one="one", four="lane3", flow="flow", pair="pair",
              flow64="flow64", pair64="pair64")
LANES = ("four", "flow", "pair", "flow64", "pair64")
PORTS = dict(lane3=747, flow=747, pair=751, flow64=749, pair64=753)


def check(ok, name):
    if not ok:
        raise ValueError(f"Product evidence mismatch in {name}")


def read():
    result = {}
    for directory, names in [("", "archive timing stages pilots shared local micro one-micro time totals"),
                             ("flow/", "flow pair flow64 pair64 cadence filter pairs micro time timing stages totals"),
                             ("window/", "profiles histograms select")]:
        for name in names.split():
            with (HERE / directory / (name+".csv")).open() as f:
                result[directory+name] = list(csv.DictReader(f))
    with (HERE.parent / "ilp/observations.csv").open() as stream:
        result["ilp"] = list(csv.DictReader(stream))
    return result


def clocks(records, data):
    timing = index(data["timing"], "design")
    fresh = index(data["flow/timing"], "name")
    archives = index(data["archive"], "core")
    check(len(timing)==len(TAGS) and len(fresh)==len(LANES) and len(archives)==len(TAGS)-1, "clock coverage")
    for tag, core in TAGS.items():
        proof = timing[tag,]
        design = records["designs"][core]
        if tag != "i":
            b = archives[core,]
            check(b["design"]==tag and b["trace_sha256"]==archives["d7mul",]["trace_sha256"]
                  and b["sha256"]==archives["d7mul",]["sha256"] and b["retired"]=="804"
                  and b["expected"]=="1809" and int(b["cycles"])==design["cycles"]["dsp_bench"], core)
        if (core,) in fresh:
            companion = fresh[core,]
            check(all(companion[k]==proof[k] for k in proof if k!="design")
                  and companion["input_bits"]=="168" and
                  int(companion["output_bits"])==PORTS[tag], core)
        groups = []
        if tag.startswith("lane"):
            groups = [g for g in data["stages"] if g["trial"]==tag[-1]]
            if tag=="lane3":
                replay = [g for g in data["flow/stages"] if g["design"]==core]
                check([{k:v for k,v in g.items() if k!="design"} for g in replay]==
                      [{k:v for k,v in g.items() if k!="trial"} for g in groups],"C repeated paths")
        elif tag in ("flow","pair","flow64","pair64"):
            groups = [g for g in data["flow/stages"] if g["design"]==core]
        if groups:
            paths(design, dict(proof, rtl_sha256=proof["rtl_manifest_sha256"]), index(groups, "group"))
        else:
            check(proof["rtl_manifest_sha256"]==design["rtl_sha256"] and
                  proof["netlist_sha256"]==design["netlist_sha256"] and
                  close(proof["um2"],design["area_um2"]) and all(
                      close(proof[k],1000-float(design[v+"_slack_ps"]))
                      for k,v in (("r2r","r2r"),("overall","all_path"))), core)
    return {key: timing[tag,] for key,tag in CONFIG.items()}


def rate(n, c, timing):
    return dict(retired=n, cycles=c, ipc=n/c, cpi=c/n, reg_us=c*float(timing["r2r"])/1e6,
                all_us=c*float(timing["overall"])/1e6)


def diagnostics(data, timing):
    cad = index(data["flow/cadence"],"design","name","scope","event")
    filters = index(data["flow/filter"],"design","opt")
    base = index(data["one-micro"],"name")
    micro = index(data["flow/micro"],"design","name")
    eligible = index(data["flow/pairs"],"opt","name","scope")
    check(len(base)==6 and len(micro)==6*len(LANES) and len(cad)==156 and len(filters)==12
          and len(eligible)==53, "diagnostics")
    for (label, name, scope, event), r in cad.items():
        counts = [int(r["width"+str(i)]) for i in range(5)]
        c, n = int(r["clocks"]), int(r["count"])
        check(sum(counts)==c==int(r["last"])-int(r["first"])+1 and
              sum(i*v for i,v in enumerate(counts))==n and min(counts)>=0 and
              0 <= int(r["longest_four"]) <= counts[4] and close(n/c,r["rate"]), (name,event))
        if scope != "kernel PC span":
            continue
        control = base[name,]
        s = control if label=="one" else micro[TAGS[CONFIG[label]],name]
        check(all(s[k]==control[k] for k in ("trace_sha256","image_sha256","products",
              "kernel_retired","checked_outputs","program_retired")), name)
        a = eligible["assembly",name,"kernel"]
        check(a["trace"]==s["trace_sha256"] and int(s.get("linked",0)) <= int(a["distinct_other"]), name)
        if event=="multiply":
            check(n==int(s["products"]) and c==int(s["grant_span"]) and
                  all(counts[i]==int(s[f"grant{i}"]) for i in range(5)), name)
        else:
            check(n==int(s["kernel_retired"]) and (event!="retire" or c==int(s["retirement_span"])), name)
        if label!="one":
            check(close(s["reg_us"],int(s["cycles"])*float(timing[label]["r2r"])/1e6), name)
    trials = index(data["micro"], "trial","name")
    check(len(trials)==18, "pilot diagnostics")
    for (trial,name), row in trials.items():
        c = micro["mul4",name]
        check(trial in ("1","2","3") and all(row[k]==c[k] for k in base[name,] if k!="units")
              and row["units"]=="4", (trial,name))
    return cad, filters, eligible


def render(records, data):
    timing = clocks(records, data)
    cad, filters, eligible = diagnostics(data, timing)
    initial = index(data["time"],"opt","name","scope")
    current = index(data["flow/time"],"design","opt","name","scope")
    raw = {label:index(data[source],"opt","name") for label,source in
           (("four","local"),("flow","flow/flow"),("pair","flow/pair"),
            ("flow64","flow/flow64"),("pair64","flow/pair64"))}
    for label,isa in (("i","rv32i"), ("one","rv32i_zmmul")):
        raw[label] = index([r for r in data["shared"] if r["isa"]==isa], "opt","name")
    check(len(initial)==47 and len(current)==47*len(LANES) and all(len(v)==45 for v in raw.values()),"coverage")
    for r in data["pilots"]:
        d = next(x for x in data["timing"] if x["design"]=="lane"+r["trial"])
        ref = raw["four"][r["opt"],r["name"]]
        check(all(close(r[k],v) for k,v in rate(int(ref["retired"]),int(ref["cycles"]),d).items()),
              ("pilot",r["name"]))
    check(len(index(data["pilots"],"trial","opt","name"))==21, "pilots")
    obs = index(data["ilp"],"build","program")
    rows = []
    for (opt, name, scope), old in initial.items():
        p = "kernel_" if scope=="kernel" else ""
        adj = eligible[opt,name,scope]
        if name!="fir" and opt!="archive":
            original = raw["i"][opt,name]
            control = obs[opt,name]
            check(all(original[k]==control[v] for k,v in (
                  ("sha256","image_sha256"), ("trace_sha256","trace_sha256"),
                  ("cycles","cycles"), ("retired","retired"), ("expected","expected"))), name)
        for label in LABELS:
            iz = "i" if label=="i" else "z"
            r = raw[label][opt,name]
            n, c = int(r[p+"retired"]), int(r[p+"cycles"])
            z = rate(n,c,timing[label])
            check((r["sha256"],r["trace_sha256"],r["expected"]) ==
                  (old[iz+"_image"],old[iz+"_trace"],old["expected"]), (label,name))
            if label in ("i","one","four"):
                check(all(close(old[label+"_"+k],v) for k,v in z.items()), (label,name))
            if name=="fir":
                check(r["verified_outputs"]=="1024" and
                      int(r["kernel_end"])-int(r["kernel_start_exclusive"])==int(r["kernel_cycles"]), label)
            if label!="i":
                check(r["hw_mul"]==adj["mul"] and all(r[k]==raw["one"][opt,name][k] for k in
                      ("hw_mulh","hw_mulhu","hw_mulhsu","loads","stores","branches","jumps")),name)
                check(adj["trace"]==r["trace_sha256"] and int(adj["retired"])==n and
                      int(adj["distinct_other"])+int(adj["twice"])+int(adj["discard"])==int(adj["adjacent"]),
                      (name,scope))
                if name=="fir":
                    event = "kernel retirement interval" if p else "program"
                    e = cad[label,"fir-"+opt,event,"retire"]
                    check(int(e["clocks"])==c and int(e["count"])==n, event)
                    f = filters[label,opt]
                    check(f["trace"]==adj["trace"] and f["cycles"]==r["kernel_cycles"]
                          and f["retired"]==r["kernel_retired"] and f["waits"]=="0"
                          and int(f["memory_acks"])==int(f["loads"])+int(f["stores"])
                          and 0<=int(f["full_pending_no_grants"])<=min(int(f["pending_no_grants"]),
                              int(f["full"]))<=int(f["cycles"]), label)
            if label in LANES:
                m = current[TAGS[CONFIG[label]],opt,name,scope]
                check(m["trace"]==r["trace_sha256"] and m["image"]==r["sha256"] and
                      all(close(m[k],v) for k,v in z.items()) and close(m["speedup_c"],
                          float(old["four_reg_us"])/z["reg_us"]), (name,label))
                linked = int(m["fused"])
                check(m["eligible"]==adj["distinct_other"] and 0<=linked<=int(m["eligible"])
                      and (label in ("pair","pair64") or linked==0) and int(m["operations"])==n-linked, name)
                if not p:
                    bins = [int(m[f"retire{i}"]) for i in range(5)]
                    check(sum(bins)==c and sum(i*v for i,v in enumerate(bins))==n and
                          int(m["granted_pairs"])>=linked and m["grants"]==r["issued"], name)
            if name not in ("fir","dsp"):
                rows.append(dict(opt=opt, program=name, design=label, **z, image=r["sha256"],
                                 trace=r["trace_sha256"], vs_i=float(old["i_reg_us"])/z["reg_us"],
                                 vs_c=float(old["four_reg_us"])/z["reg_us"]))
    check(len(rows)==42*len(LABELS),"21 paired programs at two levels")
    by_program = index(rows, "opt","program","design")
    for (opt, name, _), r in by_program.items():
        baseline = by_program[opt,name,"flow"]
        r["relative_i"] = 1/r["vs_i"]
        r["vs_flow"] = baseline["reg_us"]/r["reg_us"]
        r["saved_flow"] = baseline["cycles"]-r["cycles"]
        r["parity_flow_ps"] = baseline["reg_us"]*1e6/r["cycles"]
    outputs = portfolio(rows, data, timing)
    outputs.update(render_window(data, timing, cad, filters, current))
    outputs.update(compare_windows(data, timing, current))
    return outputs


def portfolio(rows, data, timing):
    prior = index(data["totals"],"design","opt")
    latest = index(data["flow/totals"],"design","opt")
    check(len(prior)==6 and len(latest)==2*len(LANES), "totals")
    body, totals = [], []
    for opt in ("o1","o3"):
        for label in LABELS:
            g = [r for r in rows if r["design"]==label and r["opt"]==opt]
            n = sum(r["retired"] for r in g)
            c = sum(r["cycles"] for r in g)
            z = rate(n,c,timing[label])
            gm = geometric_mean(r["ipc"] for r in g)
            vs_i = sum(r["vs_i"]*r["reg_us"] for r in g)/z["reg_us"]
            vs_c = sum(r["vs_c"]*r["reg_us"] for r in g)/z["reg_us"]
            wins_c = sum(r["vs_c"]>1 for r in g)
            check(len(g)==21, (opt,label))
            if (label,opt) in prior:
                r = prior[label,opt]
                check(all(close(r[k],v) for k,v in z.items()) and close(r["gm_ipc"],gm), label)
            if label in LANES:
                key = TAGS[CONFIG[label]]
                r = latest[key,opt]
                samples = [m for m in data["flow/time"] if m["design"]==key and m["opt"]==opt
                           and m["name"]!="fir"]
                check(all(close(r[k],v) for k,v in z.items()) and close(r["gm_ipc"],gm)
                      and close(r["speedup_c"],vs_c) and int(r["wins_c"])==wins_c and all(
                          sum(int(m[k]) for m in samples)==int(r[k]) for k in
                          ("eligible","fused","operations","grants","granted_pairs")), label)
            vs_flow = sum(r["vs_flow"]*r["reg_us"] for r in g)/z["reg_us"]
            totals.append(dict(opt=opt,design=label,**z,gm_ipc=gm,speedup_i=vs_i,relative_i=1/vs_i,
                               speedup_c=vs_c,faster_c=wins_c,speedup_flow=vs_flow,
                               faster_flow=sum(r["vs_flow"]>1 for r in g)))
            body.append([opt.upper(),LABELS[label],f"{n:,}",f"{c:,}",f"{n/c:.3f}",f"{gm:.3f}",
                         f'{z["reg_us"]/1000:.3f}',f"{vs_i:.3f}"])
    links = []
    for opt in ("o1","o3"):
        x = latest["muladd",opt]
        y = latest["mulflow",opt]
        links.append(f'{int(x["fused"]):,}')
        check(int(x["retired"])==int(y["retired"]),opt)
    extra = (r"\newcommand{\LinkedAtOne}{" + links[0] + "}\n" +
             r"\newcommand{\LinkedAtThree}{" + links[1] + "}\n")
    return {"products.tex":tex("ProductWorkRows",body)+extra,
            "products/suite.csv":text(rows), "products/cohorts.csv":text(totals)}
