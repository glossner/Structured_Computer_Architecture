"""Validate the fixed-window name sweep and derive teaching tables from measured events."""
import csv
from decimal import Decimal as D
from pathlib import Path
from statistics import geometric_mean

from collect_names import BLOCKS, CORES, PROGRAM
from replay_scalars import require
from throughput_tables import MICRO, csv_text, index, register_key, tex

HERE = Path(__file__).resolve().parent


def read():
    def rows(path):
        with (HERE / (path + ".csv")).open() as f:
            return list(csv.DictReader(f))
    data = {key: rows("names/" + key) for key in ("cadence", "stages", "timing", "trace", "suite", "guards")}
    data["ref"] = [r for r in rows("ilp/observations") if r["build"] in ("o1", "o3")]
    for key in ("timing", "suite", "cadence"):
        data["previous_" + key] = rows("throughput/" + key)
    return data


def check_stream(data):
    runs = index(data["cadence"], lambda r: (r["core"], r["kind"], int(r["count"]), int(r["waits"])))
    edges = index(data["trace"], lambda r: (r["core"], int(r["cycle"])))
    require(set(edges) == {(k, c) for k in CORES for c in range(1, 22)}, "Incomplete opening trace")
    require(set(runs) == {(k, *m) for k in CORES for m in MICRO}, "Missing stream")
    previous = index([r for r in data["previous_cadence"] if r["core"] in ("retimed", "credit")],
                     lambda r: (r["core"], r["kind"], int(r["count"]), int(r["waits"])))
    for (core, *test), row in runs.items():
        base = previous["retimed", *test]
        require(all(row[k] == base[k] for k in ("width", "active", "retired", "image_sha256", "trace_sha256")),
                "Microtest image or stream changed")
        if (register_key(core), *test) in previous:
            require(dict(row, core=register_key(core)) == previous[register_key(core), *test], "Cadence control")
        for s, k in (("grant", "issued"), ("commit", "retired")):
            bins = [int(row[f"{s}{i}"]) for i in range(5)]
            require(sum(bins) == int(row["cycles"]) and sum(i * b for i, b in enumerate(bins)) == int(row[k]),
                    "Width histogram changed")
    for core, phys in CORES.items():
        long = runs[core, "independent", 32768, 0]
        short = runs[core, "independent", 4096, 0]
        clocks = int(long["cycles"]) - int(short["cycles"])
        require(D(28672) / clocks == (D("3.5") if phys == 64 else 4) and
                int(long["prf"]) == (1170 if phys == 64 else 0), "Missing independent gap")
        free = phys - 32
        for c in range(1, 22):
            v = edges[core, c]
            require(int(v["free"]) == free and (int(v["prf"]), int(v["rob"])) ==
                    (int(phys == 64 and c in (11, 19)), 0), "Incorrect guard or free count")
            require(int(v["allocated"]) == (4 if c >= 3 and free >= 4 else 0) and
                    int(v["grants"]) == (4 if c >= 6 and (phys > 64 or c not in (13, 21)) else 0) and
                    int(v["freed"]) == int(v["commits"]) == (4 if c >= 11 and (phys > 64 or c != 18) else 0),
                    "Opening cadence")
            require(int(v["rows"]) == min(6, max(c - 5, 0)) - int(phys == 64 and (13 <= c <= 18 or c == 21)),
                    "Unexpected row occupancy")
            free += int(v["freed"]) - int(v["allocated"])
        # The trace stops midstream after cycle 21. The full-run collector
        # separately checks that every name returns at the mailbox.
        require(phys - 32 - free == (28 if phys == 64 else 32), "Opening ownership")


def check_paths(records, data):
    timing = index(data["timing"], lambda r: r["core"])
    old = index(data["previous_timing"], lambda r: r["core"])
    stages = index(data["stages"], lambda r: (r["core"], r["group"]))
    require(set(timing) == set(CORES) and len(stages) == 19 * len(CORES), "Missing maps")
    for core, t in timing.items():
        d = records["designs"][register_key(core)]
        if core in old:
            require(old[core] == t, "Existing map changed")
        else:
            require(all(t[k] == d[k] for k in ("rtl_sha256", "netlist_sha256")), "Stale hardware")
        paths = [g for (k, _), g in stages.items() if k == core]
        require(sum(int(g["registers"]) for g in paths) == int(t["flops"]) == d["flops"] and
                int(t["cells"]) == d["cells"] and D(t["um2"]) == D(str(d["area_um2"])), "Cell accounting")
        for g in paths:
            require(abs(sum(D(g[f]) for f in ("cq_ps", "comb_ps", "setup_ps")) - D(g["period_ps"])) < D(".01"),
                    "Stage budget changed")
        ps = D(t["r2r"])
        require(ps == max(D(g["period_ps"]) for g in paths) == 1000 - D(str(d["r2r_slack_ps"])) and
                any((g["launch"], g["capture"], D(g["period_ps"])) ==
                    (d["r2r_start"], d["r2r_end"], ps) == (t["r2r_from"], t["r2r_to"], ps) for g in paths),
                "Worst path differs")
        require(max(D(t[x]) for x in ("inputs", "outputs", "through")) <= ps ==
                D(t["overall"]) == 1000 - D(str(d["all_path_slack_ps"])) and
                int(t["electrical"]) == 0 and D(t["hold"]) >= 0, "Timing boundary changed")
    return timing


def check_programs(records, data):
    runs = index(data["suite"], lambda r: (r["core"], r["build"], r["name"]))
    old = index(data["previous_suite"], lambda r: (r["core"], r["build"], r["name"]))
    refs = index(data["ref"], lambda r: (r["build"], r["program"]))
    require(len(refs) == 43 and set(runs) == {(k, *t) for k in CORES for t in refs}, "Expected 4 x 43")
    for (k, build, name), r in runs.items():
        ref = refs[build, name]
        require([r[f] for f in ("retired", "trace", "image_sha256", "result")] ==
                [ref[f] for f in ("retired", "trace_sha256", "image_sha256", "expected")], "Stream mismatch")
        if build == "o1":
            require(int(r["cycles"]) == records["designs"][register_key(k)]["cycles"][name], "Cycle mismatch")
        if k in ("credit64", "credit"):
            before = old[k, build, name]
            require(all(r[f] == before[f] for f in r.keys() & before.keys()), "Changed control")
        n = int(r["cycles"])
        hist = [int(r[f"group{i}"]) for i in range(5)]
        require(sum(hist) == n and sum(i * v for i, v in enumerate(hist)) == int(r["retired"]), "Retire bins")
        codes = [int(r[key]) for key in BLOCKS]
        prior = sum(int(r[key]) for key in ("stop", "redirects", "wait", "port"))
        require(min(codes) >= 0 and sum(codes) == n, "Incomplete priority partition")
        require(int(r["waw"]) + int(r["robFull"]) <= n and
                int(r["robFull"]) - int(r["control"]) <= prior and
                int(r["prfFull"]) - int(r["waw"]) <= prior + int(r["control"]),
                "Priority incompatible with guard counts")
        require(0 <= int(r["waw"]) <= int(r["prfFull"]) <= n and
                0 <= int(r["control"]) <= int(r["robFull"]) <= n and
                int(r["control"]) + int(r["waw"]) <= n, "Guard or priority counts")
        if CORES[k] >= 72:
            require(int(r["waw"]) == 0, "Unexpected independent PRF block")
        if k == "names76":
            lower = runs["names72", build, name]
            require(int(r["prfFull"]) == 0 and all(r[x] == lower[x] for x in r.keys() - {"core", "prfFull"}),
                    "Saturation control differs")
    guards = index(data["guards"], lambda r: r["core"])
    require(set(guards) == set(CORES), "Missing observation")
    for k, g in guards.items():
        r = runs[k, "o1", PROGRAM]
        space, full, both = (int(g[x]) for x in ("prf_with_row_space", "prf_full_no_request", "prf_and_rob"))
        require(g["name"] == PROGRAM and g["build"] == "o1" and min(space, full, both) >= 0 and
                both <= int(r["robFull"]) and space + full + both == int(r["prfFull"]) and
                int(r["waw"]) <= space + full and (CORES[k] < 72 or space + full == 0), "Guard intersection")
    return runs, guards


def render(records, data):
    check_stream(data)
    timing = check_paths(records, data)
    runs, guards = check_programs(records, data)
    detail, cohorts, area, totals, sample = [], [], [], [], []
    for core, phys in CORES.items():
        t = timing[core]
        ps = D(t["r2r"])
        g = guards[core]
        a = runs[core, "o1", PROGRAM]
        sample.append([phys, *(f"{int(g[x]):,}" for x in ("prf_with_row_space", "prf_full_no_request", "prf_and_rob")),
                       f"{int(a['waw']):,}", f"{int(a['cycles']):,}"])
        for cohort in ("o1", "o1-source", "o3"):
            names = sorted(name for k, o, name in runs if k == core and o == cohort[:2] and
                           not (cohort == "o1-source" and name == "rv32i_bench"))
            group = [runs[core, cohort[:2], name] for name in names]
            require(len(group) == (22 if cohort == "o1" else 21), "Compiler cohort")
            def total(f):
                return sum(int(r[f]) for r in group)
            c, n = total("cycles"), total("retired")
            elapsed = []
            for r in group:
                cycles = int(r["cycles"])
                before = int(runs["credit64", cohort[:2], r["name"]]["cycles"])
                speed = before * D(timing["credit64"]["r2r"]) / (cycles * ps)
                elapsed.append(speed)
                if cohort != "o1-source":
                    detail.append(dict(core=core, build=cohort, name=r["name"], cycles=cycles,
                                       retired=r["retired"], ipc=f"{D(r['retired']) / cycles:.9f}",
                                       period_ps=ps, us=f"{cycles * ps / 10**6:.9f}",
                                       saved_cycles=before - cycles, speedup_vs_64=f"{speed:.9f}"))
            gm = geometric_mean(int(r["retired"]) / int(r["cycles"]) for r in group)
            cohorts.append(dict(core=core, names=phys, cohort=cohort, images=len(names), retired=n, cycles=c,
                                weighted_ipc=f"{D(n) / c:.9f}", gm_ipc=f"{gm:.9f}", robFull=total("robFull"),
                                prfFull=total("prfFull"), waw=total("waw"), control=total("control"),
                                period_ps=ps, MHz=f"{10**6 / ps:.6f}", ms=f"{ps * c / 10**9:.9f}",
                                faster_than_64=sum(x > 1 for x in elapsed)))
            if cohort == "o1":
                area.append([phys, phys-32, (phys-1).bit_length(), f"{total('robFull'):,}", f"{total('prfFull'):,}",
                             f"{total('waw'):,}", f"{D(t['um2']):,.1f}", f"{ps:,.4f}"])
            if cohort != "o1-source":
                totals.append([phys, cohort.upper(), f"{c:,}", f"{D(n)/c:.6f}", f"{gm:.4f}",
                               f"{ps * c / 10**9:.3f}", f"{total('waw'):,}"])
    edge = [[CORES[r["core"]], r["free"], r["allocated"], r["freed"],
             int(r["free"]) + int(r["freed"]) - int(r["allocated"]), r["rows"]]
            for r in data["trace"] if r["cycle"] == "11"]
    return {"names/times.csv": csv_text(detail), "names/cohorts.csv": csv_text(cohorts),
            "names.tex": tex("NameEdgeRows", edge) + tex("NamePressureRows", area) + tex("NameProgramRows", sample) +
                         tex("NameCostRows", totals)}
