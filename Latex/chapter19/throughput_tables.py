"""Check measured grant cadence, mapped bottlenecks and same-image runtime."""
from collections import defaultdict
import csv
from decimal import Decimal as D
from io import StringIO
from pathlib import Path
import re
from statistics import geometric_mean

HERE = Path(__file__).resolve().parent
PATH = HERE / "throughput"
BASE = {"credit64": "credit64", "credit": "credit64", "ahead": "ahead",
        "relay": "ahead", "tag": "ahead", "simul1": "simul1", "solo1": "simul1"}
LABEL = {"credit64": "Retimed 64", "credit": "Credit 68", "ahead": "Ahead",
         "relay": "Relay", "tag": "Tag", "simul1": "Simul 1", "solo1": "Solo 1"}
SCALAR = ("issue1 issue2 issue3 issue4 reorder specu unified early combined balanced pair32 quad32 quad64 "
          "deep retimed credit drain sustained ahead relay tag").split()
NAMES = ("In-order 1|DuoIssue|In-order 3|In-order 4|Reorder|Specu|Unified|Early|Combined|Balanced|"
         "Pair 32|Quad 32|Quad 64|Deep|Retimed|Credit|D7|Sustained|Ahead|Relay|Tag").split("|")
SMT = [key + str(n) for key in ("simul", "solo") for n in (1, 2, 4)]
MICRO = [("independent", 4096, 0), ("independent", 32768, 0), ("dependent", 64, 0),
         ("load", 64, 0), ("load", 64, 6), ("redirect", 32, 0)]


def require(test, msg):
    if not test:
        raise ValueError("Cadence study " + msg)


def read():
    def table(path):
        with path.open() as f:
            return list(csv.DictReader(f))
    data = {s: table(PATH / (s + ".csv"))
            for s in ("cadence", "timing", "stages", "suite", "shared", "edges", "harts", "loss")}
    data["refs"] = table(HERE / "ilp/observations.csv")
    data["smt"] = table(HERE / "smt/smt-timing.csv")
    data["prior"] = table(HERE / "retirement/controls.csv")
    data["ahead"] = table(HERE / "targets/suite.csv")
    return data


def index(rows, key):
    found = {key(r): r for r in rows}
    require(len(found) == len(rows), "has duplicate measurements")
    return found


def csv_text(rows):
    f = StringIO()
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


def tex(cmd, rows):
    return "\\newcommand{\\" + cmd + "}{%\n" + "".join(
        " & ".join(str(x) for x in r) + r" \\" + "\n" for r in rows) + "}\n"


def check_micro(data):
    runs = index(data["cadence"], lambda r: (r["core"], int(r["active"]), r["kind"],
                                             int(r["count"]), int(r["waits"])))
    cores = [(k, 1) for k in SCALAR] + [(k, n) for k in SMT for n in range(1, int(k[-1])+1)]
    require(set(runs) == {(*k, *m) for k in cores for m in MICRO}, "missing microtest")
    hashes = {}
    for r in data["prior"]:
        if r["core"] == "drain":
            hashes[r["kind"], int(r["count"])] = r["image_sha256"], r["trace_sha256"]
    metrics, panel, smt = [], [], []
    for k, n in cores:
        rows = [runs[(k, n, *m)] for m in MICRO]
        width = int(k[-1]) if k.startswith("issue") else (1 if k == "reorder" else
            2 if k in ("specu", "unified", "early", "combined", "balanced", "pair32") else 4)
        for r, (kind, count, wait) in zip(rows, MICRO):
            clock, retired = int(r["cycles"]), int(r["retired"])
            require(int(r["width"]) == width and clock > 0, "bad issue width or cycles")
            expected = {"load": count * 2 + 5, "redirect": count + 5}.get(kind, count + 3)
            require(retired == n * expected, "wrong retirement count")
            digest = r["image_sha256"], r["trace_sha256"]
            require(all(re.fullmatch("[a-f0-9]{64}", d) for d in digest) and
                    digest == hashes.setdefault((kind, count), digest), "changed directed stream")
            transfers = n * (count + 1 if kind == "load" else 1)
            require(int(r["ack"]) == transfers and
                    int(r["wait"]) == wait + sum(i % (wait+1) for i in range(1, transfers)),
                    "wrong port schedule")
            for tag, total in (("grant", int(r["issued"])), ("commit", retired)):
                hist = [int(r[tag + str(i)]) for i in range(5)]
                require(sum(hist) == clock and min(hist) >= 0 and not sum(hist[width+1:])
                        and sum(i * c for i, c in enumerate(hist)) == total
                        and int(r[tag+"_streak"]) <= hist[width], "lost clock or slot")
        small, large, chain, load, delayed, branch = rows
        extra = int(large["cycles"]) - int(small["cycles"])
        rate = D(28672 * n) / extra
        limit = (D("3.5") if k in ("deep", "retimed") else
                 D(2) if k == "drain" or (k.startswith("simul") and n == 1) else D(width))
        require(abs(D(28672*n) / limit - extra) < 1, "unexpected incremental throughput")
        if limit == width:
            require(int(large["commit_streak"]) >= 32768 * n // width, "short full-width run")
        def sequence(prefix):
            return "/".join(large[prefix+str(i)] for i in range(5))
        metrics.append(dict(core=k, harts=n, width=width, extra_cycles=extra, ipc=f"{rate:.8f}",
                            issue_hist=sequence("grant"), retire_hist=sequence("commit"),
                            issue_streak=large["grant_streak"], retire_streak=large["commit_streak"],
                            chain=chain["cycles"], load=load["cycles"], waited=delayed["cycles"],
                            branches=branch["cycles"]))
        if k in SCALAR:
            panel.append([NAMES[SCALAR.index(k)], width, f"{rate:.4f}", large["grant_streak"],
                          large["commit_streak"], chain["cycles"], load["cycles"],
                          delayed["cycles"], branch["cycles"]])
        if k in ("retimed", "credit", "drain", "sustained", "tag"):
            smt.append([dict(zip(SCALAR, NAMES))[k], large["cycles"], *[
                large["grant"+str(i)] for i in (0, 4)], *[large["commit"+str(i)] for i in range(5)]])
    return metrics, tex("CadenceRows", panel) + tex("CadenceCountRows", smt)


def check_slots(data):
    def key(r):
        return tuple(r[q] for q in ("core", "kind", "count", "waits"))
    tests = index([r for r in data["cadence"] if r["core"] in SCALAR], key)
    loss = index(data["loss"], key)
    require(set(tests) == set(loss), "incomplete block-code coverage")
    rows = []
    for name, r in tests.items():
        z = loss[name]
        counts = [int(z[f"cycles{i}"]) for i in range(10)]
        unused = [int(z[f"idle{i}"]) for i in range(10)]
        width, cycles = int(r["width"]), int(r["cycles"])
        n, extra = int(r["retired"]), int(z["extra"])
        require(int(z["retired"]) == n and n + extra == int(r["issued"]) and extra >= 0 and
                sum(counts) == cycles and n + extra + sum(unused) == width * cycles and
                all(0 <= a <= b * width for a, b in zip(unused, counts)), "slot balance")
        k = r["core"]
        if k not in SCALAR[:5]:
            require(0 <= int(z["recovery_clocks"]) <= int(r["commit0"]) and
                    int(z["recoveries"]) == (32 if r["kind"] == "redirect" else 0),
                    "missing committed branch correction")
            if r["kind"] == "redirect" and k in (
                    "specu", "unified", "early", "combined", "quad32", "retimed", "drain", "ahead", "tag"):
                rows.append([NAMES[SCALAR.index(k)], r["cycles"], n, extra, sum(unused),
                             z["recovery_clocks"], f"{int(z['recovery_clocks'])/32:.0f}"])
    return tex("CadenceBranchRows", sorted(rows, key=lambda r: NAMES.index(r[0])))


def check_harts(data):
    stats = index(data["harts"], lambda r: (r["core"], int(r["active"]), int(r["hart"])))
    expected = set()
    for run in data["cadence"]:
        if run["core"] not in SMT or run["kind"] != "independent" or run["count"] != "32768":
            continue
        k, n, span = run["core"], int(run["active"]), int(run["cycles"])
        group = []
        for h in range(n):
            expected.add((k, n, h))
            require((k, n, h) in stats, "missing SMT stream")
            r = stats[k, n, h]
            group.append(r)
            require(0 < int(r["last_edge"]) <= span and int(r["retired"]) == 32771 and
                    r["trace"] == run["trace_sha256"], "SMT digest or final cycle")
            for prefix, total in (("commit", "retired"), ("grant", "issued")):
                hist = [int(r[prefix + str(i)]) for i in range(5)]
                require(min(hist) >= 0 and sum(hist) == span and
                        sum(i*c for i, c in enumerate(hist)) == int(r[total]), "per-hart width")
        require(max(int(r["last_edge"]) for r in group) == span and
                sum(int(r["issued"]) for r in group) == int(run["issued"]) and
                all(sum(int(r[f"commit{i}"]) for r in group) == int(run[f"commit{i}"])
                    for i in range(1, 5)), "per-hart accounting")
    require(set(stats) == expected, "unknown hart")


def check_edges(data):
    edges = index(data["edges"], lambda r: (r["core"], int(r["active"]), int(r["cycle"])))
    settings = [(c, 1) for c in ("retimed", "credit", "ahead", "relay", "tag")]
    settings += [(c, n) for c in ("simul2", "solo2") for n in (1, 2)]
    require(set(edges) == {(*s, i) for s in settings for i in range(1, 29)}, "missing sampled edge")
    for (core, n, t), r in edges.items():
        issued, retired = int(r["grants"]), int(r["commits"])
        if core in ("ahead", "relay", "tag"):
            spacing = 4 if core == "ahead" else 2
            require(r["kind"] == "dependent" and issued == (t >= 7 and (t-7) % spacing == 0)
                    and retired == (t >= 13 and (t-13) % spacing == 0), "RAW spacing")
        elif core in ("retimed", "credit"):
            gap = core == "retimed"
            require(r["kind"] == "independent" and
                    int(r["blocked_prf"]) == (gap and t >= 11 and (t-11) % 8 == 0) and
                    int(r["blocked_rob"]) == 0 and int(r["rows"]) < 8 and
                    issued == 4 * (t >= 6 and not (gap and t >= 13 and (t-13) % 8 == 0)) and
                    retired == 4 * (t >= 11 and not (gap and t >= 18 and (t-18) % 8 == 0)),
                    "credit stall or pipeline displacement")
        else:
            exchange = core == "solo2" or n == 2
            require(r["kind"] == "independent" and
                    issued == 4 * (t >= 7 and (exchange or t <= 13 or (t >= 18 and t % 2 == 0))) and
                    retired == 4 * (t >= 13 and (exchange or t % 2 == 1)) and
                    r["owner"] == (str((t-13) % n) if retired else ""), "SMT ownership")


def register_key(core):
    # Remapping the same 64-name Retimed design gives a new source
    # manifest. Its measured comparison is one cumulative row.
    return "retimed" if core == "credit64" else core


def clocks(records, data):
    times = index(data["timing"], lambda r: r["core"])
    previous_smt = index(data["smt"], lambda r: r["name"])
    families = index(data["stages"], lambda r: (r["core"], r["group"]))
    require(set(times) == set(BASE) | set(SMT) == {k[0] for k in families}, "missing timing boundary")
    for k, r in times.items():
        if k.startswith("simul"):
            require(all(previous_smt[k][f] == v for f, v in r.items() if f != "core"),
                    "original SimulNyte map differs")
        groups = [g for (core, _), g in families.items() if core == k]
        for g in groups:
            require(abs(sum(D(g[x]) for x in ("cq_ps", "comb_ps", "setup_ps"))
                        - D(g["period_ps"])) < D(".01"), "stage budget sum")
        ps, all_ps = D(r["r2r"]), D(r["overall"])
        require(sum(int(g["registers"]) for g in groups) == int(r["flops"]) and
                ps == max(D(g["period_ps"]) for g in groups) and
                0 < ps <= all_ps == max(ps, *(D(r[f]) for f in ("inputs", "outputs", "through") if r[f])),
                "missing endpoints or changed critical path")
        require(any(g["launch"] == r["r2r_from"] and g["capture"] == r["r2r_to"]
                    and D(g["period_ps"]) == ps for g in groups), "different worst register pair")
        require(D(r["hold"]) >= 0 and int(r["electrical"]) == 0, "hold or electrical violation")
        require(all(re.fullmatch("[0-9a-f]{64}", r[q]) for q in ("netlist_sha256", "rtl_sha256")),
                "incomplete hardware identity")
        if k in BASE:
            d = records["designs"][register_key(k)]
            if k != "credit64":
                require(all(d[q] == r[q] for q in ("netlist_sha256", "rtl_sha256")), "control map changed")
            require(ps == 1000 - D(str(d["r2r_slack_ps"])) and
                    all_ps == 1000 - D(str(d["all_path_slack_ps"])) and
                    D(r["um2"]) == D(str(d["area_um2"])) and int(r["cells"]) == d["cells"]
                    and r["r2r_from"] == d["r2r_start"] and r["r2r_to"] == d["r2r_end"],
                    "different cumulative map")
    return times


def performance(records, data, timing):
    refs = index([r for r in data["refs"] if r["build"] in ("o1", "o3")],
                 lambda r: (r["build"], r["program"]))
    tests = index(data["suite"], lambda r: (r["core"], r["build"], r["name"]))
    require(len(refs) == 43 and set(tests) == {(k, *key) for k in BASE for key in refs},
            "needs seven complete sets of 22 original and 21 O3 programs")
    ahead = index([r for r in data["ahead"] if r["core"] == "ahead"], lambda r: (r["build"], r["name"]))
    results, totals, table = [], [], []
    for k in BASE:
        ps = D(timing[k]["r2r"])
        for (o, name), ref in sorted(refs.items()):
            r = tests[k, o, name]
            require([r[f] for f in ("retired", "trace", "image_sha256", "result")] ==
                    [ref[f] for f in ("retired", "trace_sha256", "image_sha256", "expected")],
                    "changed program, result or commit digest")
            if k == "simul1":
                require(r["cycles"] == ref["cycles"], "SMT baseline schedule")
            if k == "ahead":
                require(all(v == ahead[o, name][field] for field, v in r.items()), "Ahead control")
            if o == "o1":
                require(int(r["cycles"]) == records["designs"][register_key(k)]["cycles"][name], "cumulative cycles")
            c, n = int(r["cycles"]), int(r["retired"])
            if k not in SMT:
                g = [int(r[f"group{i}"]) for i in range(5)]
                require(sum(g) == c and sum(i * x for i, x in enumerate(g)) == n, "retirement groups")
                if k == "tag":
                    require(all(r[field] == tests["relay", o, name][field] for field in r if field != "core"),
                            "different Relay and Tag cycle counters")
            supplied, ideal, four = (int(r["issued"]), int(ref["w4n32"]), int(ref["latFour"]))
            require(0 < n <= supplied <= 4*c and n <= 4*ideal and n <= 4*four,
                    "invalid issue or reference schedule")
            elapsed = ps * c / 10**6
            t0 = D(timing[BASE[k]]["r2r"]) * D(tests[BASE[k], o, name]["cycles"]) / 10**6
            results.append(dict(core=k, build=o, name=name, retired=n, cycles=c, ipc=f"{D(n)/c:.8f}",
                                period_ps=ps, time_us=elapsed, control=BASE[k], speedup=f"{t0/elapsed:.8f}",
                                unfilled=4*c-supplied, extra=supplied-n, slot_use=f"{n/(4*c):.8f}",
                                ideal32_cycles=ideal, ideal32_ipc=f"{n/ideal:.8f}",
                                latFour_cycles=four, latFour_ipc=f"{n/four:.8f}",
                                ipc_fraction_ideal32=f"{ideal/c:.8f}"))
        for label in ("original", "matched", "o3"):
            cohort = [r for r in results if r["core"] == k and
                      r["build"] == ("o3" if label == "o3" else "o1")
                      and (label != "matched" or r["name"] != "rv32i_bench")]
            c, n = (sum(r[q] for r in cohort) for q in ("cycles", "retired"))
            elapsed_ms = sum(r["time_us"] for r in cohort) / 1000
            require(len(cohort) == (22 if label == "original" else 21), "different build set")
            gm = geometric_mean(r["retired"] / r["cycles"] for r in cohort)
            base_ms = next((row["ms"] for row in totals if row["core"] == BASE[k] and
                            row["cohort"] == label), elapsed_ms)
            speed = base_ms / elapsed_ms
            totals.append(dict(core=k, cohort=label, images=len(cohort), cycles=c, retired=n,
                               total_ipc=f"{D(n)/c:.8f}", gm_ipc=f"{gm:.8f}", period_ps=ps,
                               MHz=f"{10**6/ps:.5f}", ms=elapsed_ms, control=BASE[k],
                               ideal32_ipc=f"{n/sum(r['ideal32_cycles'] for r in cohort):.8f}",
                               latFour_ipc=f"{n/sum(r['latFour_cycles'] for r in cohort):.8f}",
                               ipc_fraction_ideal32=f"{sum(r['ideal32_cycles'] for r in cohort)/c:.8f}",
                               extra_grants=sum(r["extra"] for r in cohort),
                               unfilled=sum(r["unfilled"] for r in cohort),
                               at_least_two=sum(r["retired"] >= 2*r["cycles"] for r in cohort),
                               speedup=f"{speed:.8f}", faster=sum(D(r["speedup"]) > 1 for r in cohort)))
            if label != "matched":
                table.append([LABEL[k], "22" if label == "original" else "21", f"{c:,}", f"{n/c:.4f}",
                              f"{gm:.4f}", f"{elapsed_ms:.3f}", f"{speed:.3f}"])
    return refs, results, totals, tex("CadenceTimeRows", table)


def contention(data, refs, timing):
    # Each batch list contains the same four jobs. With two harts a
    # barrier separates batches. Do not sum per-hart completion times.
    by_run = defaultdict(list)
    for r in data["shared"]:
        by_run[r["mode"], r["build"], int(r["n"]), r["kind"]].append(r)
    comparison = []
    batches = ("coremark", "dhrystone", "statemate", "nettle-aes")
    expected = set()
    for mode in ("simul", "solo"):
        for n in (2, 4):
            key = mode + str(n)
            for opt in ("o1", "o3"):
                for case in ("copies", "mixed"):
                    labels = ["copies"] if case == "copies" else [f"batch{i}" for i in range(0, 4, n)]
                    cycles = total = mixed = contested = 0
                    for label in labels:
                        group = mode, opt, n, label
                        expected.add(group)
                        harts = sorted(by_run[group], key=lambda x: int(x["hart"]))
                        require([int(r["hart"]) for r in harts] == list(range(n)), "incomplete shared run")
                        span = max(int(r["cycles"]) for r in harts)
                        for h, r in enumerate(harts):
                            name = "coremark" if label == "copies" else batches[int(label[5:]) + h]
                            ref = refs[opt, name]
                            require(r["program"] == name and int(r["makespan"]) == span and
                                    r["trace"] == ref["trace_sha256"] and r["result"] == ref["expected"]
                                    and r["image_sha256"] == ref["image_sha256"] and
                                    r["retired"] == ref["retired"] and int(r["waits"]) == 0 and
                                    0 < int(r["cycles"]) <= span and int(r["issued"]) >= int(r["retired"]),
                                    "different task, digest or batch timeline")
                            total += int(r["retired"])
                        cycles += span
                        for field in ("mixed", "contested"):
                            require(len({r[field] for r in harts}) == 1 and
                                    0 <= int(harts[0][field]) <= span, "inconsistent shared cycle counts")
                        mixed += int(harts[0]["mixed"])
                        contested += int(harts[0]["contested"])
                    comparison.append(dict(core=key, build=opt, kind=case,
                                           jobs=n if case == "copies" else 4,
                                           useful_instructions=total, cycles=cycles,
                                           aggregate_ipc=f"{total/cycles:.8f}", mixed=mixed,
                                           contested=contested, ms=D(timing[key]["r2r"]) * cycles / 10**9))
    require(set(by_run) == expected, "unexpected concurrency test")
    return comparison


def service(data, timing, comparison):
    """Service times start at batch admission. Exclude the preceding barrier."""
    alone = index(data["suite"], lambda r: (r["core"], r["build"], r["name"]))
    decisions = index(comparison, lambda r: (r["core"], r["build"], r["kind"]))
    groups, rows = defaultdict(list), []
    for r in data["shared"]:
        key, control = r["mode"] + r["n"], r["mode"] + "1"
        kind = "copies" if r["kind"] == "copies" else "mixed"
        job = alone[control, r["build"], r["program"]]
        cycles, solo_cycles = int(r["cycles"]), int(job["cycles"])
        shared_us = D(timing[key]["r2r"]) * cycles / 10**6
        alone_us = D(timing[control]["r2r"]) * solo_cycles / 10**6
        groups[key, r["build"], kind].append((r["kind"], solo_cycles/cycles, alone_us, shared_us))
        rows.append(dict(core=key, build=r["build"], batch=r["kind"], hart=r["hart"],
                         name=r["program"], cycles=cycles, single_cycles=solo_cycles,
                         extra_cycles=cycles-solo_cycles, ipc=f"{int(r['retired'])/cycles:.8f}",
                         us=shared_us, single_us=alone_us, slowdown=f"{shared_us/alone_us:.8f}"))
    serial = {}
    for identity, jobs in groups.items():
        result = decisions[identity]
        fairness = []
        for label in sorted({j[0] for j in jobs}):
            p = [j[1] for j in jobs if j[0] == label]
            fairness.append(sum(p)**2/(len(p)*sum(x*x for x in p)))
        single = sum(j[2] for j in jobs)/1000
        result.update(serial_ms=single, speedup_serial=f"{single/result['ms']:.8f}",
                      min_batch_jain=f"{min(fairness):.8f}",
                      worst_slowdown=f"{max(j[3]/j[2] for j in jobs):.8f}")
        key, build, kind = identity
        if kind == "mixed":
            task = key[:-1] + "1", build
            require(serial.setdefault(task, single) == single, "unmatched serial job list")
    return rows, serial


def render(records, data):
    cadence, micro = check_micro(data)
    check_edges(data)
    check_harts(data)
    micro += check_slots(data)
    timing = clocks(records, data)
    refs, results, totals, speed = performance(records, data, timing)
    shared = contention(data, refs, timing)
    service_times, serial = service(data, timing, shared)
    paths, multi = [], []
    for key, label in LABEL.items():
        t = timing[key]
        paths.append([label, f"{D(t['r2r']):,.3f}", f"{D(t['overall']):,.3f}",
                      f"{10**6/D(t['r2r']):,.1f}", f"{int(t['cells']):,}", f"{D(t['um2']):,.1f}"])
    for key in SMT:
        t = timing[key]
        jobs = [r for r in shared if r["core"] == key and r["kind"] == "mixed"]
        multi.append([("Simul " if key.startswith("simul") else "Solo ") + key[-1],
                      f"{D(t['r2r']):,.2f}", f"{D(t['overall']):,.2f}", f"{D(t['um2']):,.0f}",
                      *([f"{r['ms']:.3f}" for r in jobs] if jobs else
                        [f"{serial[key, build]:.3f}" for build in ("o1", "o3")])])
    return {"throughput.tex": "% Generated by summary.py\n" + micro + speed
            + tex("CadencePathRows", paths) + tex("CadenceSmtRows", multi),
            "throughput/directed.csv": csv_text(cadence),
            "throughput/execution.csv": csv_text(results),
            "throughput/cohorts.csv": csv_text(totals),
            "throughput/service.csv": csv_text(service_times),
            "throughput/concurrent.csv": csv_text(shared)}
