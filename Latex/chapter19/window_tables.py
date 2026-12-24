"""Check occupancy, bank readiness and elapsed time for both product windows."""
from collections import defaultdict
from decimal import Decimal as D
from itertools import product

from audit_tables import tex
from retirement_tables import index, text

# Key in the probe, label used by the earlier product study, printed name.
CORES = {"mulflow": ("flow", "Flow"), "flow64": ("flow64", "Flow64"),
         "muladd": ("pair", "Pair"), "pair64": ("pair64", "Pair64")}
DEMOS = {"mul": "Independent", "halves": "All four forms", "recurrence": "Dependent",
         "mul-add": "Alternating", "fir-taps": "Interleaved", "fir-sliding": "Sliding",
         "fir-o1": "Compiled O1", "fir-o3": "Compiled O3"}
EVENTS = "issue retire occupancy pending free awake eligible banks rob_block prf_block joined linked".split()
INTERVAL = "retire_interval"


def check(ok, key):
    if not ok:
        raise ValueError(f"Product window disagreement at {key}")


def observe(data, cad, filters):
    summaries = index(data["window/profiles"], "design", "name", "scope")
    check(set(summaries) == set(product(CORES, DEMOS, ("program", INTERVAL))), "coverage")
    bins = defaultdict(dict)
    for r in data["window/histograms"]:
        key = r["design"], r["name"], r["scope"]
        event = r["event"]
        check(key in summaries and event in EVENTS, key)
        h = bins[key, event]
        n = int(r["bin"])
        check(n not in h and int(r["clocks"]) > 0 and
              all(r[k] == summaries[key][k] for k in ("first", "last")), (r, key))
        h[n] = int(r["clocks"])
    for k, r in summaries.items():
        core, name, scope = k
        label = CORES[core][0]
        entries = 64 if core.endswith("64") else 32
        limits = dict(zip(EVENTS, (4, 4, entries//4, entries, entries+16, entries,
                                   entries, 4, 1, 1, 2, 2)))
        c = int(r["clocks"])
        check(0 < c == int(r["last"])-int(r["first"])+1 and int(r["first"]) > 0, k)
        for e in EVENTS:
            h = bins[k, e]
            check(sum(h.values()) == c and min(h) >= 0 and max(h) <= limits[e] and
                  sum(n*v for n,v in h.items()) == int(r[e]), (k,e))
        check(int(r["min_free"]) == min(bins[k,"free"]) and
              int(r["max_pending"]) == max(bins[k,"pending"]), k)
        check(0 <= int(r["rob_block"]) <= int(r["occupied_full"]) ==
              bins[k,"occupancy"].get(entries//4,0), k)
        check(int(r["prf_block"]) == 0 and int(r["issue"]) == int(r["banks"])+int(r["joined"]), k)
        awake, ready = bins[k,"awake"], bins[k,"eligible"]
        cap = lambda b: sum(min(4,n)*v for n,v in b.items())
        check(int(r["wb_restricted_slots"]) == cap(awake)-cap(ready) >= 0 and
              int(r["bank_gap_slots"]) == cap(ready)-int(r["banks"]) >= 0 and
              int(r["no_eligible"])+int(r["cleanup"]) == ready.get(0,0), k)
        check(0 <= int(r["pending_no_issue"]) <= bins[k,"issue"].get(0,0), k)
        if core in ("mulflow","flow64"):
            check(int(r["joined"]) == int(r["linked"]) == 0, k)
        if name in ("fir-o1", "fir-o3"):
            interval = "kernel retirement interval" if scope == INTERVAL else "program"
            for event, kind in (("grant","issue"),("retire","retire")):
                a = cad[label, name, interval, event]
                check(c == int(a["clocks"]) and all(int(a[f"width{i}"]) ==
                      bins[k,kind].get(i,0) for i in range(5)), (k, event))
            if scope == INTERVAL:
                f = filters[label, name[-2:]]
                check(all(r[x] == f[y] for x,y in (("occupied_full","full"),
                      ("pending_no_issue","pending_no_grants"), ("memory_ack","memory_acks"),
                      ("memory_wait","waits"), ("retire","retired"))), k)
        elif scope == INTERVAL:
            a = cad[label, name, "kernel PC span", "retire"]
            check(c == int(a["clocks"]) and int(r["retire"]) == int(a["count"]) and
                  all(int(a[f"width{i}"]) == bins[k,"retire"].get(i,0) for i in range(5)), k)
    return summaries, bins


def render_window(data, timing, cad, filters, current):
    s, bins = observe(data, cad, filters)
    select = index(data["window/select"], "design")
    check(set(select) == {(d,) for d in CORES}, "product path coverage")
    groups = index(data["flow/stages"], "design", "group")
    micro = index(data["flow/micro"], "design", "name")
    budget, kernel, clock, slots, pairs = [], [], [], [], []
    for d, (label, title) in CORES.items():
        t = timing[label]
        reg, pins = float(t["r2r"]), float(t["overall"])
        path = select[d,]
        period = D(path["period_ps"])
        prefix = "lowOrHigh_unit" if d in ("muladd", "pair64") else "value_data_unit"
        delay = sum(D(path[key]) for key in ("cq_ps","comb_ps","setup_ps"))
        check(path["launch"].startswith(prefix) and path["capture"].startswith("results")
              and 0 < period <= D(t["r2r"]) and period-D("666.667") == D(path["excess_ps"])
              and abs(delay-period) <= (int(path["levels"])+3)*D("0.00005"), d)
        budget.append([title, f'{float(t["um2"]):,.0f}',
                       *(f'{float(groups[d,g]["period_ps"]):.2f}' for g in ("grants","reserved")),
                       f"{reg:.2f}", f"{pins:.2f}", f"{1e6/reg:,.1f}"])
        for name, tag in DEMOS.items():
            k = d,name,INTERVAL
            r = s[k]
            c,n = int(r["clocks"]),int(r["retire"])
            if name in ("fir-o1","fir-o3"):
                source = current[d, name[-2:], "fir","kernel"]
                check(int(source["cycles"]) == c and int(source["retired"]) == n and
                      int(source["fused"]) == int(r["linked"]), k)
                products = 4096
            else:
                source = micro[d,name]
                products = int(source["products"])
                check(int(source["linked"]) == int(r["linked"]) and
                      int(source["cycles"]) == int(s[d,name,"program"]["clocks"]), k)
            kernel.append(dict(core=d, kernel=name, retired=n, cycles=c, ipc=n/c, cpi=c/n,
                               products=products, products_per_cycle=products/c,
                               outputs=1024 if name.startswith("fir") else "",
                               links=int(r["linked"]), reg_us=c*reg/1e6, all_us=c*pins/1e6))
    results = index(kernel, "core", "kernel")
    for name, tag in DEMOS.items():
        a, b = [results[d, name] for d in ("mulflow", "flow64")]
        check(len({results[d,name]["retired"] for d in CORES}) == 1, name)
        clock.append([tag, *(x for r in (a,b) for x in
                     (f'{r["cycles"]:,}', f'{r["ipc"]:.3f}', f'{r["reg_us"]:.3f}'))])
        if name in ("mul", "fir-taps","fir-sliding","fir-o1","fir-o3"):
            for d in ("mulflow","flow64"):
                k = d,name,INTERVAL
                r = s[k]
                h = bins[k,"eligible"]
                slots.append([tag, str(64 if d=="flow64" else 32), *[f"{x:,}" for x in (
                    int(r["occupied_full"]), int(r["rob_block"]), int(r["max_pending"]),
                    int(r["no_eligible"]), sum(v for i,v in h.items() if i>=4),
                    bins[k,"issue"].get(4,0), bins[k,"retire"].get(4,0))]])
        if name in ("mul-add", "fir-taps", "fir-o1","fir-o3"):
            z = results["pair64",name]
            pairs.append([tag,f'{z["links"]:,}',f'{b["cycles"]-z["cycles"]:,}',
                          f'{b["reg_us"]:.3f}', f'{z["reg_us"]:.3f}'])
    return {"products/window/kernels.csv":text(kernel),
            "window.tex":(tex("ProductWindowPaths",budget)+tex("ProductWindowTimes",clock)+
                          tex("ProductWindowSlots",slots)+tex("ProductWindowLinks",pairs))}


def compare_windows(data, timing, current):
    """Hold ISA, build and input fixed. Compare window size and pairing separately."""
    rows, means, pressure, changes = [], {}, [], []
    for opt in ("o1","o3"):
        for d, (label, title) in CORES.items():
            batch = [r for r in data["flow/"+label] if r["opt"]==opt and r["name"]!="fir"]
            check(len(batch)==len({r["name"] for r in batch})==21, (d,opt))
            samples = [current[d,opt,r["name"],"program"] for r in batch]
            def total(k):
                return sum(int(r[k]) for r in samples)
            c, n = total("cycles"), total("retired")
            blocked = sum(int(r["robFull"]) for r in batch)
            redirects = sum(int(r["redirects"]) for r in batch)
            conflicts = sum(int(r["memConflict"]) for r in batch)
            check(all(0 <= int(r[k]) <= int(r["cycles"]) for r in batch
                      for k in ("robFull", "redirects", "memConflict")), (d,opt))
            check(n <= total("grants") <= 4*c, (d,opt))
            check(sum(total(f"retire{i}") for i in range(5)) == c and
                  sum(i*total(f"retire{i}") for i in range(5)) == n, (d,opt))
            means[d,opt] = dict(cycles=c, retired=n, linked=total("fused"), issued=total("grants"),
                                blocked=blocked, empty=total("retire0"), four=total("retire4"),
                                redirects=redirects, excess_grants=total("grants")-n,
                                mem_conflict=conflicts)
            pressure.append([opt.upper(), title, *(f"{100*v/c:.2f}" for v in (
                blocked, total("retire0"), total("retire4"))),
                f'{total("grants")/c:.3f}', f'{n/c:.3f}', f'{total("fused"):,}'])
        for a,b in (("mulflow","flow64"), ("muladd","pair64"),
                    ("mulflow","muladd"), ("flow64","pair64")):
            def metric(d, key):
                return float(timing[CORES[d][0]][key])
            x, y = means[a,opt], means[b,opt]
            check(x["retired"] == y["retired"], (a,b,opt))
            t0,t1 = metric(a,"r2r"), metric(b,"r2r")
            ca, cb = x["cycles"], y["cycles"]
            def wins(key):
                pa,pb = metric(a,key),metric(b,key)
                return sum(int(r["cycles"])*pb < int(current[a,opt,name,scope]["cycles"])*pa
                           for (core,build,name,scope),r in current.items()
                           if (core,build,scope)==(b,opt,"program") and name!="fir")
            reg = cb*t1/(ca*t0)
            pins = cb*metric(b,"overall")/(ca*metric(a,"overall"))
            rows.append(dict(build=opt,control=a,candidate=b,retired=x["retired"],
                control_cycles=ca,candidate_cycles=cb,saved_cycles=ca-cb,
                control_reg_ms=ca*t0/1e9,candidate_reg_ms=cb*t1/1e9,
                parity_ps=ca*t0/cb,reg_ratio=reg,all_ratio=pins,wins=wins("r2r"),
                wins_all=wins("overall"),area_ratio=metric(b,"um2")/metric(a,"um2")))
            changes.append([opt.upper(),CORES[a][1],CORES[b][1],f"{ca-cb:,}",
                            f"{ca*t0/cb:.2f}",f"{reg:.3f}",f"{pins:.3f}",str(rows[-1]["wins"])])
    return {"products/window/comparisons.csv":text(rows),
            "products/window/activity.csv":text([dict(core=d,build=opt,**a)
                                                 for (d,opt),a in means.items()]),
            "window_work.tex":tex("ProductWindowActivity",pressure)+tex("ProductWindowChanges",changes)}
