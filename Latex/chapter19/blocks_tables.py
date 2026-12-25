"""Check the two-control study and derive timing, slot and filter comparisons."""
from decimal import Decimal as D
from pathlib import Path
from statistics import geometric_mean

from collect_blocks import CORES, EARLY, FIELDS, PILOT
from collect_cadence import read as rows
from replay_scalars import require
from throughput_tables import MICRO, csv_text, index, tex

HERE = Path(__file__).resolve().parent
ALL = ("tag", *CORES)
FILTERS = ("fir-alu", "fir-load", "fir-store", "fir-o1", "fir-o3")
CATEGORIES = ("cleanup_slots", "empty_slots", "scarce_slots", "bank_slots", "excess_grants",
              "retired")


def read():
    data = {key: rows(HERE / "blocks" / (key + ".csv")) for key in
            ("suite", "timing", "stages", "cadence", "fir", "pilot", "sizing")}
    for key in ("timing", "suite", "cadence", "stages"):
        data["control_" + key] = [r for r in rows(HERE / "throughput" / (key + ".csv"))
                                  if r["core"] == "tag"]
    data["refs"] = [r for r in rows(HERE / "ilp/observations.csv") if r["build"] in ("o1", "o3")]
    data["software"] = [r for r in rows(HERE / "products/shared.csv")
                        if r["name"] == "fir" and r["isa"] == "rv32i"]
    data["flow"] = [r for r in rows(HERE / "products/flow/time.csv")
                    if r["design"] == "mulflow" and r["opt"] != "archive"]
    data["flow_totals"] = [r for r in rows(HERE / "products/flow/totals.csv")
                           if r["design"] == "mulflow"]
    return data


def check_paths(records, data):
    timing = index(data["control_timing"] + data["timing"], lambda r: r["core"])
    stages = index(data["control_stages"] + data["stages"], lambda r: (r["core"], r["group"]))
    require(set(timing) == set(ALL), "Missing hardware")
    panel = []
    for k in ALL:
        t = timing[k]
        d = records["designs"][k]
        paths = [s for (core, group), s in stages.items() if core == k]
        require(sum(int(s["registers"]) for s in paths) == int(t["flops"]) == d["flops"]
                and int(t["cells"]) == d["cells"] and D(t["um2"]) == D(str(d["area_um2"])),
                "Map inventory")
        for s in paths:
            require(abs(sum(D(s[f]) for f in ("cq_ps", "comb_ps", "setup_ps"))
                        - D(s["period_ps"])) < D(".01"), "Stage does not sum")
        r, a = D(t["r2r"]), D(t["overall"])
        require(r == max(D(s["period_ps"]) for s in paths) == 1000-D(str(d["r2r_slack_ps"]))
                and any((s["launch"], s["capture"], D(s["period_ps"])) ==
                        (d["r2r_start"], d["r2r_end"], r) == (t["r2r_from"], t["r2r_to"], r)
                        for s in paths), "R2R boundary")
        require(max(r, *(D(t[z]) for z in ("inputs", "outputs", "through"))) == a ==
                1000-D(str(d["all_path_slack_ps"])) and
                int(t["electrical"]) == 0 and D(t["hold"]) >= 0, "All-path timing or min checks")
        panel.append([k.title(), *(f"{D(stages[k, g]['period_ps']):.1f}"
                                  for g in ("fetch", "stack", "grants", "write")),
                      f"{r:.3f}", f"{a:.3f}", f"{int(t['flops']):,}", f"{D(t['um2']):,.1f}"])
    return timing, panel


def check_cadence(data):
    runs = index(data["control_cadence"] + data["cadence"],
                 lambda r: (r["core"], r["kind"], int(r["count"]), int(r["waits"])))
    require(set(runs) == {(k, *m) for k in ALL for m in MICRO}, "Directed matrix")
    for (core, *test), r in runs.items():
        base = runs["tag", *test]
        require(all(r[k] == base[k] for k in ("width", "active", "retired", "image_sha256",
                                               "trace_sha256", "ack", "wait")), "Directed stream")
        for s, k in (("grant", "issued"), ("commit", "retired")):
            bins = [int(r[f"{s}{i}"]) for i in range(5)]
            require(sum(bins) == int(r["cycles"]) and min(bins) >= 0 and
                    sum(i * v for i, v in enumerate(bins)) == int(r[k]), "Directed histogram")
        if test == ["independent", 32768, 0]:
            require(int(r["cycles"]) - int(runs[core, "independent", 4096, 0]["cycles"]) == 7168
                    and int(r["commit_streak"]) == 8192, "Width limit changed")


def slots(r):
    x = {k: int(r[k]) for k in FIELDS}
    c, a, n, issued = (x[k] for k in ("cycles", "active", "retired", "issued"))
    require(min(x.values()) >= 0 and c - a == x["redirects"] == x["branchMiss"] + x["jalrMiss"]
            and x["grant0"] == x["noReady"] + c - a and x["recoveryBubbles"] <= x["group0"],
            "Cleanup or idle edge mismatch")
    for prefix, total in (("grant", issued), ("group", n), ("controlIssue", None)):
        bins = [x[f"{prefix}{i}"] for i in range(5)]
        require(sum(bins) == c and (total is None or sum(i * v for i, v in enumerate(bins)) == total),
                "Missing edges or inconsistent count")
    require(x["multiTaken"] <= x["multi"] <= a and x["peakTaken"] <= 8 and
            x["peakTaken"] <= x["peakControls"] <= 32 and
            x["follow"] + x["retry"] <= x["fetch"] <= a and
            issued <= x["dispatched"] <= 4*x["pushed"] and x["dispatched"] <= x["words"],
            "Impossible block flow")
    if r["core"] in ("tag", "scout"):
        require(x["follow"] == x["retry"] == 0, "Unexpected successor lookup")
    if r["core"] in ("scout", "coupled"):
        load, safe, offers, deliveries, rereads, lead = (int(r[k]) for k in EARLY)
        require(load >= safe >= offers >= deliveries >= rereads >= 0 and
                x["loads"] >= rereads and lead >= rereads, "Scratch approval sequence")
    else:
        require(all(r[k] == "" for k in EARLY), "Unexpected preview port")
    lost = (4*(c-a), 4*x["noReady"], 4*(a-x["noReady"])-issued-x["constrained"],
            x["constrained"], issued-n, n)
    require(min(lost) >= 0 and sum(lost) == 4*c, "Issue reconciliation")
    return dict(zip(CATEGORIES, lost))


def check_cases(data, records):
    refs = index(data["refs"], lambda r: (r["build"], r["program"]))
    runs = index(data["control_suite"] + data["suite"], lambda r: (r["core"], r["build"], r["name"]))
    require(len(refs) == 43 and set(runs) == {(k, *t) for k in ALL for t in refs}, "Suite matrix")
    for (core, opt, name), r in runs.items():
        ref = refs[opt, name]
        require((r["image_sha256"], r["trace"], r["result"], r["retired"]) ==
                (ref["image_sha256"], ref["trace_sha256"], ref["expected"], ref["retired"]),
                "Different program or retirement stream")
        if opt == "o1":
            require(int(r["cycles"]) == records["designs"][core]["cycles"][name], "Cumulative mismatch")
        if core != "tag":
            slots(r)
    sample = index(data["pilot"], lambda r: (r["core"], r["name"]))
    require(set(sample) == {(k, n) for k in ALL for n in PILOT}, "Missing pilot")
    for (core, name), r in sample.items():
        s = runs[core, "o1", name]
        require(all(r[k] == s[k] for k in r.keys() & s.keys()), "Pilot changed")
        slots(r)
    sizes = index(data["sizing"], lambda r: (r["build"], r["program"]))
    require(sizes.keys() == refs.keys(), "Missing sizing input")
    for case, v in sizes.items():
        require(v["retired"] == refs[case]["retired"] and
                int(v["exits"]) <= int(v["transitions"]) < int(v["retired"]), "Stream length")
        for n in ("16", "32", "64", "128"):
            require(0 <= int(v["hit"+n]) <= int(v["exits"]) and
                    0 <= int(v["waste"+n]) <= int(v["transitions"])-int(v["exits"]), "Route event")
    return runs, sample


def filters(data, timing):
    f = index(data["fir"], lambda r: (r["core"], r["program"]))
    sw = index(data["software"], lambda r: "fir-" + r["opt"])
    require(set(f) == {(k, m) for k in ALL for m in FILTERS}, "Missing filter")
    detail, panel = [], []
    for m in FILTERS:
        control = f["tag", m]
        if m in sw:
            require(all(control[k] == sw[m][j] for k, j in (("image_sha256", "sha256"),
                        ("trace_sha256", "trace_sha256"), ("kernel_retired", "kernel_retired"))),
                    "Changed software filter")
        cells = [m[4:].upper(), f"{int(control['kernel_retired']):,}"]
        for k in ALL:
            r = f[k, m]
            require(all(r[z] == control[z] for z in ("image_sha256", "trace_sha256", "kernel_retired",
                        "retired")) and int(r["outputs"]) == 1024, "Different filter work")
            c, n = int(r["kernel_cycles"]), int(r["kernel_retired"])
            require(0 < n <= 4*c and c < int(r["cycles"]), "Missing filter work")
            us = D(timing[k]["r2r"])*c/10**6
            detail.append(dict(**r, ipc=f"{n/c:.8f}", kernel_us=f"{us:.8f}",
                               all_us=f"{D(timing[k]['overall'])*c/10**6:.8f}"))
            cells.append(f"{c:,}")
        panel.append(cells)
    return detail, panel


def same_work(data, runs, timing):
    # The completed algorithms match. The images, implementation and retirements differ.
    totals = index(data["flow_totals"], lambda r: r["opt"])
    flow = index(data["flow"], lambda r: (r["opt"], r["name"], r["scope"]))
    require(len(flow) == 46 and len(totals) == 2, "Incomplete product reference")
    detail, panel = [], []
    for opt in ("o1", "o3"):
        names = sorted(n for core, b, n in runs if core == "tag" and b == opt and n != "rv32i_bench")
        require(len(names) == 21, "Same-work list")
        products = [flow[opt, n, "program"] for n in names]
        f = totals[opt]
        for col in ("cycles", "retired"):
            require(sum(int(r[col]) for r in products) == int(f[col]), "Flow cohort mismatch")
        for k in ALL:
            ps = D(timing[k]["r2r"])
            c = n = 0
            for other in products:
                case = runs[k, opt, other["name"]]
                c += int(case["cycles"])
                n += int(case["retired"])
                us = ps*int(case["cycles"])/10**6
                detail.append(dict(build=opt, program=other["name"], rv32i_core=k,
                                   rv32i_retired=case["retired"], rv32i_cycles=case["cycles"],
                                   rv32i_us=f"{us:.8f}", zmmul_core="mulflow",
                                   zmmul_retired=other["retired"], zmmul_cycles=other["cycles"],
                                   zmmul_us=f"{D(other['reg_us']):.8f}",
                                   speedup_to_flow=f"{us/D(other['reg_us']):.8f}"))
            if k == "tag":
                panel.append([opt.upper(), "RV32I", "Tag", f"{n:,}", f"{c:,}", f"{n/c:.5f}",
                              f"{c*ps/10**9:.3f}"])
        panel.append([opt.upper(), "RV32I+Zmmul", "Flow32", f"{int(f['retired']):,}",
                      f"{int(f['cycles']):,}", f"{D(f['ipc']):.5f}", f"{D(f['reg_us'])/1000:.3f}"])
    return detail, panel


def render(records, data):
    check_cadence(data)
    timing, paths = check_paths(records, data)
    runs, sample = check_cases(data, records)
    filter_times, fir = filters(data, timing)
    comparisons, algorithms = same_work(data, runs, timing)
    detail, totals, bins, decomposition, factorial = [], [], [], [], []
    times, probes, pilots, symptoms = [], [], [], []
    for core in ALL:
        ps = D(timing[core]["r2r"])
        all_ps = D(timing[core]["overall"])
        r = sample[core, "coremark"]
        pilots.append([core.title(), *(f"{int(r[z]):,}" for z in
                      ("cycles", "multiTaken", "peakTaken", "noReady", "constrained")),
                      f"{int(r['rereads']):,}" if r["rereads"] else "---",
                      f"{int(r['cycles'])*ps/10**6:.2f}"])
        for cohort in ("o1", "o1-source", "o3"):
            build = cohort[:2]
            names = sorted(name for k, b, name in runs if k == core and b == build and
                           not (cohort == "o1-source" and name == "rv32i_bench"))
            require(len(names) == (22 if cohort == "o1" else 21), "Wrong compiler cohort")
            cases = [runs[core, build, name] for name in names]

            def total(key):
                return sum(int(r[key]) for r in cases)

            c, n = total("cycles"), total("retired")
            base = sum(int(runs["tag", build, p]["cycles"]) for p in names)
            tag_ps = D(timing["tag"]["r2r"])
            gm = geometric_mean(int(r["retired"]) / int(r["cycles"]) for r in cases)
            wins = 0
            costs = []
            for r in cases:
                name, clk = r["name"], int(r["cycles"])
                t = int(runs["tag", build, name]["cycles"])
                wins += int(t*tag_ps > clk*ps)
                if cohort != "o1-source":
                    detail.append(dict(core=core, build=build, name=name, cycles=clk, retired=r["retired"],
                                       ipc=f"{int(r['retired'])/clk:.8f}", period_ps=ps,
                                       us=f"{clk*ps/10**6:.9f}", all_us=f"{clk*all_ps/10**6:.9f}",
                                       speedup_tag=f"{t*tag_ps/(clk*ps):.8f}"))
                if core != "tag":
                    costs.append(slots(r))
                    if cohort != "o1-source":
                        bins.append(dict(core=core, build=build, name=name,
                                         slots=4*clk, **costs[-1]))
            t = dict(core=core, cohort=cohort, images=len(cases), cycles=c, retired=n,
                     ipc=f"{D(n)/c:.8f}", gm_ipc=f"{gm:.8f}", ps=ps, MHz=f"{10**6/ps:.5f}",
                     ms=f"{c*ps/10**9:.9f}", all_ms=f"{c*all_ps/10**9:.9f}",
                     wins=wins, speedup=f"{base*tag_ps/(c*ps):.8f}", parity_ps=f"{base*tag_ps/c:.4f}",
                     robFull=total("robFull"), redirects=total("redirects"),
                     recoveryBubbles=total("recoveryBubbles"), issued=total("issued"))
            totals.append(t)
            if cohort != "o1-source":
                enabled = core in ("scout", "coupled")
                checked = total("rereads") if enabled else 0
                symptoms.append([core.title(), cohort.upper(),
                                 f"{100*total('multiTaken')/c:.2f}" if core != "tag" else "---",
                                 f"{total('redirects'):,}", f"{100*total('recoveryBubbles')/c:.2f}",
                                 f"{100*total('robFull')/c:.2f}",
                                 f"{100*checked/total('loads'):.2f}" if enabled else "---",
                                 f"{total('lead')/checked:.2f}" if checked else "---"])
                times.append([core.title(), cohort.upper(), f"{c:,}", f"{D(n)/c:.5f}",
                              f"{gm:.5f}", f"{c*ps/10**9:.3f}", f"{base*tag_ps/c:.2f}",
                              f"{wins}/{len(cases)}" if core != "tag" else "---"])
            if core == "tag":
                continue
            shares = {k: sum(r[k] for r in costs) for k in CATEGORIES}
            require(sum(shares.values()) == 4*c, "Inconsistent slot total")
            counters = {k: total(k) for k in FIELDS if k not in
                        ("peakControls", "peakTaken", "result", "cycles", "retired", "constrained")}
            extra = {k: total(k) if core in ("scout", "coupled") else "" for k in EARLY}
            decomposition.append(dict(core=core, cohort=cohort, cycles=c, **shares, **counters, **extra))
            if cohort != "o1-source":
                probes.append([core.title(), cohort.upper(), *(f"{25*v/c:.2f}" for v in shares.values())])
    for build, name in sorted({(r["build"], r["name"]) for r in data["suite"]}):
        a, b, s, both = (int(runs[k, build, name]["cycles"]) for k in ALL)
        factorial.append(dict(build=build, name=name, tag=a, tandem=b, scout=s, coupled=both,
                              route_saving=a-b, preview_saving=a-s, joint_saving=a-both,
                              route_given_preview=s-both, preview_given_route=b-both,
                              extra_saving=b+s-a-both))
    return {"blocks/algorithms.csv": csv_text(comparisons),
            "blocks/cohorts.csv": csv_text(totals), "blocks/time.csv": csv_text(detail),
            "blocks/slots.csv": csv_text(bins), "blocks/causes.csv": csv_text(decomposition),
            "blocks/interaction.csv": csv_text(factorial), "blocks/kernel.csv": csv_text(filter_times),
            "blocks.tex": tex("BlockPathRows", paths) + tex("BlockTimeRows", times) +
                          tex("BlockSlotRows", probes) + tex("BlockSymptomRows", symptoms) +
                          tex("BlockFilterRows", fir) +
                          tex("BlockPilotRows", pilots) + tex("BlockWorkRows", algorithms)}
