"""Connect the Chapter 19 target replay, retirement streams and matched timing."""
import csv
from decimal import Decimal as D
from pathlib import Path
from statistics import geometric_mean

from call_tables import paths
from retirement_tables import index, text

HERE = Path(__file__).resolve().parent
BASE = {"sustained": "Sustained"}
MODES = {"btb": "BTB-D", "btbif": "BTB-F", "ras": "Both", "stack": "RAS", "ahead": "Ahead"}
GROUPS = (("o1", 22), ("o1", 21), ("o3", 21))


def check(ok, detail):
    if not ok:
        raise ValueError(f"Inconsistent target study: {detail}")


def read():
    def rows(path):
        with (HERE / path).open() as f:
            return list(csv.DictReader(f))
    data = {name: rows(f"targets/{name}.csv") for name in
            ("suite", "stages", "timing", "depth", "sites", "reuse", "slots", "sweep",
             "baseline", "ras", "redirect", "steering", "window")}
    data["reference"] = rows("ilp/observations.csv")
    data["controls"] = rows("retirement/suite.csv")
    return data


def select(rows, build, count, key="program"):
    return [r for r in rows if r["build"] == build and
            (count == 22 or r[key] != "rv32i_bench")]


def total(rows, key):
    return sum(int(r[key]) for r in rows)


def replay(data):
    base = index(data["baseline"], "build", "program")
    reference = index(data["reference"], "build", "program")
    check(base.keys() == reference.keys() and len(base) == 64, "reference cohort")
    sizes = index(data["sweep"], "build", "program", "scope", "phase", "entries", "ways")
    ras = index(data["ras"], "build", "program", "depth")
    check(len(sizes) == 64*64 and len(ras) == 4*64, "profile size")
    def partition(rows, *keys):
        groups = {}
        for r in rows:
            groups.setdefault(tuple(r[k] for k in keys), []).append(r)
        return groups
    reuse = partition(data["reuse"], "build", "program", "scope", "phase")
    depth = partition(data["depth"], "build", "program")
    sites = partition(data["sites"], "build", "program")
    check(depth.keys() == {k for k in base if k[0] in ("o1", "o3")}, "depth cohort")
    check(sites.keys() == base.keys(), "site cohort")
    for k, ref in reference.items():
        b = {field: int(value) for field, value in base[k].items()
             if field not in ("program", "build", "mpki")}
        for field, name in (("retired", "retired"), ("conditional", "dbr"), ("jal", "djal"),
                            ("jalr", "djalr"), ("redirects", "redirects"), ("cycles", "cycles"),
                            ("conditional_redirects", "br0")):
            check(b[field] == int(ref[name]), (k, field))
        check(b["true_taken"] + b["false_negative"] == int(ref["taken"]) and
              b["true_taken"] + b["jal"] == int(ref["predictedTaken"]) and
              b["false_negative"] + b["false_positive"] == b["conditional_redirects"] and
              b["conditional_redirects"] + b["jalr"] == b["redirects"] and
              b["true_taken"] + b["true_negative"] + b["conditional_redirects"] ==
              b["conditional"], (k, "direction"))
        check(len(index(sites[k], "pc")) == len(sites[k]), "unique PCs")
        for kind, key in (("conditional", "conditional"), ("jal", "jal"), ("return", "returns"),
                          ("indirect", "jalr")):
            subset = [r for r in sites[k] if r["kind"] == kind]
            check(total(subset, "count") == b[key] - (b["returns"] if kind == "indirect" else 0)
                  and all(1 <= int(r["targets"]) <= int(r["count"]) and
                          1 <= int(r["dominant"]) <= int(r["count"]) for r in subset), (kind, k))
        for scope in ("jalr", "taken"):
            count = b["jalr"] + (b["jal"] + int(ref["taken"]) if scope == "taken" else 0)
            for phase in ("cold", "warm"):
                hist = reuse.get((*k, scope, phase), [])
                cold = total([v for v in hist if v["distance"] == "-1"], "count")
                check(total(hist, "count") == count and (phase == "cold" or not cold), (k, scope))
                for entries in (8, 16, 32, 64, 128, 256, 512, 1024):
                    distant = total([v for v in hist if int(v["distance"]) >= entries], "count")
                    for ways in (1, 2):
                        r = sizes[*k, scope, phase, str(entries), str(ways)]
                        check(count == int(r["accesses"]) ==
                              sum(int(r[n]) for n in ("cold", "capacity", "conflict", "hits"))
                              and int(r["correct"]) + int(r["wrong_target"]) == int(r["hits"])
                              and int(r["cold"]) == cold and int(r["capacity"]) <= distant, k)
        if k in depth:
            d = depth[k]
            s = ras[*k, "8"]
            check(total(d, "instructions") == b["retired"] and total(d, "returns") == b["returns"]
                  and total(d, "correct8") == int(s["correct"]) and
                  total(d, "empty8") == int(s["empty"]) and
                  [int(r["depth"]) for r in d] == list(range(len(d))), (k, "link depth"))
    sweep, nesting, kind_rows = [], [], []
    cold = [r for r in select(data["sweep"], "o1", 22)
            if r["phase"] == "cold" and r["scope"] == "jalr"]
    for entries, ways in ((8, 1), (16, 1), (32, 1), (32, 2), (64, 1), (64, 2), (128, 1),
                          (256, 1), (512, 1), (1024, 1)):
        a = [r for r in cold if (int(r["entries"]), int(r["ways"])) == (entries, ways)]
        v = [total(a, k) for k in ("accesses", "cold", "capacity", "conflict", "wrong_target", "correct")]
        sweep.append([f"{entries:,}", str(ways)] + [f"{x:,}" for x in v[1:]] +
                     [f"{100*v[-1]/v[0]:.2f}"])
    for kind, label in (("conditional", "Conditional"), ("jal", "JAL"), ("return", "Return"),
                        ("indirect", "Other JALR")):
        a = [r for r in select(data["sites"], "o1", 22) if r["kind"] == kind]
        hot = sorted((int(r["count"]) for r in a), reverse=True)
        kind_rows.append([label] + [f"{v:,}" for v in (sum(hot), len(a), total(a, "targets"),
                          sum(int(r["targets"]) > 1 for r in a), sum(hot[:8]))])
    for lo, hi in ((0, 3), (4, 4), (5, 5), (6, 6), (7, 7), (8, 8), (9, 11)):
        a = [r for r in data["depth"] if lo <= int(r["depth"]) <= hi]
        nesting.append([str(lo) if lo == hi else f"{lo}--{hi}"] +
                       [f'{total(select(a, b, n), "returns"):,}' for b, n in GROUPS])
    check(max(int(r["depth"]) for r in data["depth"]) == 11, "new depth bin")
    return {"Sizes": sweep, "Nesting": nesting, "Kinds": kind_rows}


def slots(data, images):
    counts = index(data["slots"], "core", "name")
    check(set(counts) == {(c, n) for c in ("drain", "sustained") for n in images}, "slot cohorts")
    names = (("cleanup_slots", "Redirect cleanup"), ("empty_slots", "Queue empty"),
             ("unready_slots", "Waiting, none eligible"), ("short_slots", "Short eligible set"),
             ("bank_slots", "Same-bank conflicts"), ("excess_grants", "Excess grants"),
             ("retired", "Useful retirements"))
    for (c, n), r in counts.items():
        a = {k: int(v) for k, v in r.items() if k not in ("core", "name")}
        t = a["cycles"]
        eligible = sum(i*a[f"ready{i}"] for i in range(5))
        check(a["retired"] == int(images[n]["retired"]) and
              sum(a[k] for k, _ in names) == 4*t and
              a["cleanup_slots"] == 4*a["redirects"] and
              a["empty_slots"] == 4*a["pending0"] and
              a["unready_slots"] == 4*(a["ready0"]-a["pending0"]) and
              a["short_slots"] == sum((4-i)*a[f"ready{i}"] for i in (1, 2, 3)) and
              a["bank_slots"] == eligible-a["issued"] == a["blockedBank"] and
              a["excess_grants"] == a["issued"]-a["retired"], (c, n, "issue accounting"))
    rows = []
    for k, label in names:
        r = [label]
        for c in ("drain", "sustained"):
            a = [v for (core, _), v in counts.items() if c == core]
            r += [f"{total(a, k):,}", f'{25*total(a,k)/total(a,"cycles"):.2f}']
        rows.append(r)
    return rows


def steering(data, rows, periods, work):
    trace = index(data["redirect"], "core")
    window = index(data["window"], "build", "name")
    hints = index(data["steering"], "build", "name")
    check(hints.keys() == work == window.keys() and trace.keys() == {("stack",), ("ahead",)},
          "steering cohort")
    events = []
    for core, ahead in (("stack", 0), ("ahead", 1)):
        r = trace[core,]
        check(r["first_park"] == ("23" if ahead else "") and
              [int(r[k]) for k in ("retire", "cleanup", "issue", "resumed", "empty")] ==
              [40, 41, 48-ahead, 54-ahead, 13-ahead], "ELF timeline")
        events.append([MODES[core], r["first_park"] or "---"] +
                      [r[k] for k in ("retire", "cleanup", "issue", "resumed", "empty")])

    def bins(a, key, n=5):
        return [a[key+str(j)] for j in range(n)]

    def weighted(counts):
        return sum(i*x for i, x in enumerate(counts))

    def numbers(r):
        return {k: int(v) for k, v in r.items() if k not in ("build", "name", "speedup_vs_stack")}

    accounts = []
    for b, n in sorted(work):
        a = numbers(window[b, n]) | numbers(hints[b, n])
        r, base = rows["ahead", b, n], rows["stack", b, n]
        c, f = a["cycles"], a["redirects"]
        controls = bins(a, "controlIssue")
        check(all(a[k] == int(r[k]) for k in ("cycles", "redirects", "issued", "retired",
                  "recoveryBubbles")) and a["branches"] == int(r["conditional"]) and
              a["jumps"] == int(r["jal"])+int(r["jalr"]), (b, n, "steering controls"))
        check(sum(controls) == c and a["branches"]+a["jumps"] <= weighted(controls) ==
              a["grants"] <= a["issued"] and a["earlyUsed"]+a["earlyWrong"]+a["cold"] ==
              a["cleanup"] == f and a["parked"] >= a["earlyUsed"]+a["earlyWrong"] and
              a["underHint"] <= a["parked"] <= c, "provisional targets")
        check(a["saved"] == a["gap_saved"]+a["other_saved"] == int(base["cycles"])-c and
              a["gap_saved"] == int(base["recoveryBubbles"])-a["recoveryBubbles"] and
              abs(D(hints[b, n]["speedup_vs_stack"]) -
                  int(base["cycles"])*periods["stack"]/(c*periods["ahead"])) <= D("1e-9"),
              "steering cost")
        check(all(sum(bins(a, k, width)) == c-f for k, width in
                  (("resolved", 5), ("unresolved", 33), ("ready", 5))) and
              sum(bins(a, "front")) == sum(bins(a, "issue")) == c and
              a["front4"] == f and a["pending0"] <= a["ready0"] and
              sum(bins(a, "idle", 6)) == int(r["group0"]) and
              sum(bins(a, "idle", 6)[3:]) == sum(bins(a, "headWait", 4)) and
              a["idle0"] == a["recoveryBubbles"] and
              weighted(bins(a, "issue")) == a["issued"] ==
              weighted(bins(a, "ready"))-a["blockedBank"], (b, n, "cycle partitions"))
        active = c-f
        multi = sum(bins(a, "unresolved", 33)[2:])
        check(a["underHint"] <= multi and sum(bins(a, "resolved")[2:]) <= multi, "branch overlap")
        accounts.append(dict(build=b, name=n, cycles=c, active=active, redirects=f,
                             used=a["earlyUsed"], wrong=a["earlyWrong"], absent=a["cold"],
                             parked=a["parked"], multiple=multi, parked_multiple=a["underHint"],
                             outstanding=weighted(bins(a, "unresolved", 33)),
                             multi_issue=sum(controls[2:]), multi_wb=sum(bins(a, "resolved")[2:]),
                             gaps=a["idle0"], saved=a["saved"], gaps_saved=a["gap_saved"],
                             other_saved=a["other_saved"], no_eligible=a["ready0"]-a["pending0"],
                             full_rob=a["front1"]+a["front3"], held_bank=a["blockedBank"],
                             issued=a["issued"], retired=a["retired"]))
    summary, overlap = [], []
    for b, count in GROUPS:
        sub = select(accounts, b, count, "name")
        label = ["Orig." if count == 22 else b.upper()]
        summary.append(label+[f"{total(sub, k):,}" for k in
                       ("used", "wrong", "absent", "gaps_saved", "other_saved", "saved")])
        active = total(sub, "active")
        cycles = total(sub, "cycles")
        rates = [total(sub, "outstanding")/active, 100*total(sub, "multiple")/active,
                 100*total(sub, "multi_issue")/cycles, 100*total(sub, "multi_wb")/active,
                 100*total(sub, "no_eligible")/cycles, 100*total(sub, "gaps")/cycles]
        overlap.append(label+[f"{v:.2f}" for v in rates])
    return {"Timeline": events, "Hints": summary, "Overlap": overlap}, accounts


def render(records, data):
    tables = replay(data)
    images = records["suites"]["rv32i"]["images"]
    tables["Slots"] = slots(data, images)
    times = index(data["timing"], "core")
    stages = index(data["stages"], "core", "group")
    rows = index(data["suite"], "core", "build", "name")
    controls = index(data["controls"], "core", "build", "name")
    refs = index(data["reference"], "build", "program")
    cold = index([r for r in data["sweep"] if
                  (r["scope"], r["phase"], r["entries"], r["ways"]) ==
                  ("jalr", "cold", "32", "1")], "build", "program")
    stack8 = index([r for r in data["ras"] if r["depth"] == "8"], "build", "program")
    codes = BASE | MODES
    work = {(b, n) for b, n in refs if b in ("o1", "o3")}
    check({c for c, _ in stages} == set(MODES) == {c for c, in times}, "maps")
    check(rows.keys() == {(c, b, n) for c in codes for b, n in work}, "same 43 images")
    periods = {}
    totals, programs, paths_table, runs, events = [], [], [], [], []
    for c, label in codes.items():
        design = records["designs"][c]
        p = D(1000)-D(str(design["r2r_slack_ps"]))
        periods[c] = p
        if c in MODES:
            t = times[c,]
            groups = {k: g for (core, k), g in stages.items() if core == c}
            paths(design, t, groups)
            check(max(D(t[k]) for k in ("inputs", "outputs", "through", "r2r")) ==
                  D(t["overall"]), c)
            paths_table.append([label] + [f"{D(groups[k]['period_ps']):.2f}" if k in groups
                               else "---" for k in ("fetch", "indirect", "stack", "rob")] +
                               [f"{p:.3f}", f"{D(t['overall']):.3f}", f"{D(t['um2']):,.0f}"])
        for b, n in sorted(work):
            ref, r = refs[b, n], rows[c, b, n]
            check(all(r[k] == ref[j] for k, j in (("trace", "trace_sha256"),
                  ("image_sha256", "image_sha256"), ("result", "expected"),
                  ("retired", "retired"), ("taken", "taken"), ("conditional", "dbr"),
                  ("jal", "djal"), ("jalr", "djalr"))), (c, b, n))
            if c in BASE:
                control = controls[c, b, n]
                check(all(r[k] == v for k, v in control.items()), "Sustained controls")
            if c == "btbif":
                other = rows["btb", b, n]
                check(all(r[k] == v for k, v in other.items()
                          if k not in {"core", "period_ps", "ms", "mhz", "speedup"}), "retiming")
            measures = {k: v for k, v in r.items() if k not in (
                "core", "build", "name", "trace", "image_sha256", "ipc", "ms", "period_ps",
                "mhz", "speedup", "mpki")}
            check(all(v.isdigit() for v in measures.values()), (c, b, n, "negative counter"))
            a = {k: int(v) for k, v in measures.items()}
            if c in ("ras", "stack", "ahead"):
                check(a["rasHit"] == int(stack8[b, n]["correct"]) and a["rasWrong"] == 0,
                      (c, b, n, "return replay"))
            if c in ("btb", "btbif"):
                check(a["btbHit"] == int(cold[b, n]["hits"]) and
                      a["btbWrong"] == int(cold[b, n]["wrong_target"]), "cold replay")
            cycles = a["cycles"]
            if b == "o1":
                check(cycles == design["cycles"][n], (c, n, "cumulative cycles"))
            check(sum(a[f"group{i}"] for i in range(5)) == cycles and
                  sum(i*a[f"group{i}"] for i in range(5)) == a["retired"] and
                  a["recoveryBubbles"] <= a["group0"], "retirement groups")
            check(a["redirects"] == a["branchMiss"] + a["jalrMiss"] and
                  a["jalrMiss"] == a["jalr"] - a["btbHit"] - a["rasHit"] +
                  a["btbWrong"] + a["rasWrong"] and
                  a["returnWrong"] <= a["returnHit"] <= a["btbHit"] and
                  a["rasWrong"] <= a["rasHit"] <= a["returns"] - a["returnHit"] and
                  a["btbWrong"] <= a["btbHit"] <= a["jalr"] - a["rasHit"], "target attribution")
            ms = cycles*p/D(10**9)
            base = int(rows["sustained", b, n]["cycles"])*periods["sustained"]/D(10**9)
            check(D(r["period_ps"]) == p and abs(D(r["ms"])-ms) <= D("1e-9") and
                  abs(D(r["ipc"])-D(a["retired"])/cycles) <= D("1e-9") and
                  abs(D(r["speedup"])-base/ms) <= D("1e-9"), "program timing")
            programs.append(dict(core=c, build=b, program=n, retired=a["retired"], cycles=cycles,
                                 ipc=r["ipc"], period_ps=str(p), time_us=f"{ms*1000:.6f}",
                                 relative=f"{ms/base:.8f}", speedup=f"{base/ms:.8f}",
                                 mpki=r["mpki"], redirects=a["redirects"], wrong=a["btbWrong"],
                                 ras_correct=a["rasHit"]-a["rasWrong"]))
        for build, count in GROUPS:
            subset = select([r for (core, _, _), r in rows.items() if core == c], build, count, "name")
            check(len(subset) == count, (build, count))
            i, t = total(subset, "retired"), total(subset, "cycles")
            base = sum(int(rows["sustained", build, r["name"]]["cycles"]) for r in subset)
            gm = geometric_mean(int(r["retired"])/int(r["cycles"]) for r in subset)
            ms = t*p/D(10**9)
            speed = base*periods["sustained"]/(t*p)
            columns = ("issued btbHit btbWrong rasHit rasWrong jalrMiss branchMiss redirects "
                       "recoveryBubbles group0 group4 robFull contention memConflict").split()
            a = {k: total(subset, k) for k in columns}
            totals.append(dict(core=c, build=build, images=count, retired=i, cycles=t, **a,
                               weighted_ipc=f"{i/t:.9f}", gm_ipc=f"{gm:.9f}",
                               r2r_ps=str(p), r2r_ms=f"{ms:.9f}", speedup=f"{speed:.9f}"))
            if count == 22 or build == "o3":
                runs.append([label, "Orig." if count == 22 else "O3",
                             f"{t:,}", f"{i/t:.4f}", f"{gm:.4f}",
                             f"{ms:.3f}", f"{speed:.3f}"])
            if count == 22:
                events.append([label] + [f"{v:,}" for v in (a["btbHit"], a["btbWrong"],
                              a["rasHit"], a["rasWrong"], a["jalrMiss"], a["branchMiss"])] +
                              [f"{1000*a['redirects']/i:.2f}"])
    tables.update(Paths=paths_table, Runs=runs, Events=events)
    extra, accounts = steering(data, rows, periods, work)
    tables.update(extra)
    lines = ["% Derived by summary.py from the target and retirement evidence."]
    for name, table in tables.items():
        lines.append(r"\newcommand{\Target" + name + "Rows}{%")
        lines.extend(" & ".join(r) + r" \\" for r in table)
        lines.append("}")
    return {"targets.tex": "\n".join(lines) + "\n", "targets/programs.csv": text(programs),
            "targets/totals.csv": text(totals), "targets/accounts.csv": text(accounts)}
