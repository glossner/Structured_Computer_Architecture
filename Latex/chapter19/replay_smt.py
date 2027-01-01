"""Reconstruct the SMT comparison without treating an idle hart as a completed job."""
from collections import defaultdict
from hashlib import sha256
import json
from math import isclose
import re

from replay_multiply import check_map, require
import smt_tables


def check_clocks(prior, current, receipts, d7):
    keys = {"simul1", "simul2", "simul4", "drain"}
    require(set(receipts) == keys and len(current) == len(prior) == 4, "Four matched maps")
    timing = {t["name"]: t for t in current}
    require(set(timing) == keys, "SMT maps")
    for original in prior:
        key = original["name"]
        t, p = timing[key], receipts[key]
        check_map(p)
        require(p["prior"] == original["rtl_sha256"] and p["manifest"] == t["rtl_sha256"]
                and p["netlist_sha256"] == t["netlist_sha256"], key)
        for field in ("manifest", "receipt", "prior"):
            require(re.fullmatch("[0-9a-f]{64}", p[field]), field)
        for name, field in (("cells", "standard_cells"), ("flops", "flops"), ("um2", "area_um2"),
                            ("r2r", "r2r_ps"), ("overall", "all_ps"), ("hold", "minimum_hold_slack_ps"),
                            ("electrical", "electrical_violations")):
            require(float(t[name]) == p[field], (key, name))
        for name, side in (("r2r", "r2r"), ("overall", "all")):
            require(p[side + "_path"] == [t[name + "_from"], t[name + "_to"]], (key, name))
        if key == "drain":
            for field in ("revision", "netlist_sha256", "rtl_sha256", "r2r_ps", "all_ps"):
                require(str(p[field]) == d7[field], "D7 identity " + field)
        else:
            require(p["revision"] == "d24730626f61327635bdbbe1ccb16a15d9a96756"
                    and re.fullmatch("[0-9a-f]{64}", p["simulator"]), key)
    return {n: timing[f"simul{n}"] for n in smt_tables.HARTS}


def reprice(data, clocks):
    """Keep all execution fields. Recompute only fields that depend on a map."""
    base, limit = (float(clocks[1][k]) for k in ("r2r", "overall"))
    progress, worst = defaultdict(list), defaultdict(list)
    durations = {r["name"]: int(r["cycles"]) for r in data["harts"]
                 if r["harts"] == "1" and r["batch"].startswith("copies-")}

    def update(row, **fields):
        require(fields.keys() <= row.keys(), "Unrecognized rate field")
        row.update((k, format(v, ".12g")) for k, v in fields.items())

    for h in data["harts"]:
        clock = float(clocks[int(h["harts"])]["r2r"])
        end, solo = int(h["cycles"]), durations[h["name"]]
        require(int(h["solo_cycles"]) == solo and int(h["projected_start_cycle"]) + end ==
                int(h["projected_finish_cycle"]), h["batch"])
        progress[h["batch"]].append(solo/end)
        update(h, active_ms=end*clock/1e9, added_ms=(end*clock - solo*base)/1e9,
               projected_finish_ms=int(h["projected_finish_cycle"])*clock/1e9,
               MIPS=int(h["retired"])/end*1e6/clock, time_slowdown=end*clock/(solo*base))

    for b in data["batches"]:
        n, key, cycles = int(b["harts"]), b["batch"], int(b["cycles"])
        clock = float(clocks[n]["r2r"])
        require(len(progress[key]) == n, "Incomplete " + key)
        solo = sum(int(h["solo_cycles"]) for h in data["harts"] if h["batch"] == key)
        require(int(b["solo_sum_cycles"]) == solo, "Serial work " + key)
        maximum = clock/base/min(progress[key])
        update(b, makespan_ms=cycles*clock/1e9, MIPS=int(b["retired"])/cycles*1e6/clock,
               time_speedup=solo*base/(cycles*clock), max_time_slowdown=maximum)
        copies = key.startswith("copies-")
        label = key.rsplit("-", 1 if copies else 2)[0]
        worst[label, n].append(maximum)
        if copies:
            worst["suite", n].append(maximum)

    for w in data["work"]:
        n, label = int(w["harts"]), w["cohort"]
        clock, bound, area = (float(clocks[n][f]) for f in ("r2r", "overall", "um2"))
        cycles, solo, insns = (int(w[f]) for f in ("cycles", "solo_sum_cycles", "retired"))
        require(int(w["repeats"]) == (1 if label.startswith("mix-") else 4//n)
                and int(w["measured_batches"]) == len(worst[label, n]), "Batch count")
        seconds = cycles*clock/1e12
        update(w, r2r_ms=seconds*1e3, all_ms=cycles*bound/1e9, r2r_speedup=solo*base/(cycles*clock),
               all_speedup=solo*limit/(cycles*bound), MIPS=insns/seconds/1e6,
               jobs_per_second=int(w["jobs"])/seconds, MIPS_per_mm2=insns/seconds/area,
               max_time_slowdown=max(worst[label, n]))


def check_energy(data, clocks, receipts):
    seen = set()
    for e in data["energy"]:
        n = int(e["harts"])
        watts = sum(float(e[f]) for f in ("internal_W", "switching_W", "leakage_W"))
        require(isclose(watts, float(e["total_W"]), rel_tol=2e-6) and watts > 0, "Power sum")
        require(int(e["drivers"]) == int(clocks[n]["cells"]) + int(e["data_inputs"])
                and e["data_inputs"] == clocks[n]["input_pins"] and float(clocks[n]["overall"]) < 2000
                and re.fullmatch("[0-9a-f]{64}", e["activity_sha256"]), "Driver coverage")
        pins = receipts[f"simul{n}"]["cell_inputs"] + int(clocks[n]["output_pins"]) + 1
        require(int(e["other_pins"]) == pins, "Cell inputs, output ports and clock")
        seen.add((n, e["workload"]))
    require(len(data["energy"]) == len(seen) == 6, "Activity pilots")


def render(base, rows, csv_text, d7):
    path = base / "replay/smt"
    records = json.loads((base / "records.json").read_bytes())
    data = smt_tables.read()
    smt_tables.render(records, data)
    previous = data["timing"]
    receipts = json.loads((path / "receipts.json").read_bytes())
    for key in ("timing", "stages", "energy"):
        data[key] = rows(path / f"smt-{key}.csv")
    clocks = check_clocks(previous, data["timing"], receipts, d7)
    check_energy(data, clocks, receipts)
    reprice(data, clocks)
    single = records["designs"]["simul1"]
    single.update(netlist_sha256=clocks[1]["netlist_sha256"], r2r_slack_ps=1000-float(clocks[1]["r2r"]),
                  all_path_slack_ps=1000-float(clocks[1]["overall"]))
    smt_tables.render(records, data)
    files = {}
    for name in ("work", "harts", "batches"):
        body = csv_text(data[name])
        require(sha256(body.encode()).hexdigest() == (path / f"{name}.sha256").read_text().strip(),
                "Recalculation differs from the measured replay of " + name)
        files[f"smt/smt-{name}.csv"] = body

    old = {r["harts"]: r for r in rows(base / "smt/smt-work.csv") if r["cohort"] == "suite"}
    lines = ["% Generated by replay_tables.py", r"\newcommand{\ReplaySmtRows}{%"]
    for w in data["work"]:
        if w["cohort"] != "suite":
            continue
        n = w["harts"]
        c = clocks[int(n)]
        lines.append(f"{n} & {float(w['aggregate_ipc']):.3f} & {float(c['r2r']):.2f} & "
                     f"{float(c['overall']):.2f} & {float(old[n]['r2r_ms']):,.2f} & "
                     f"{float(w['r2r_ms']):,.2f} & {float(w['all_ms']):,.2f} & "
                     f"{float(w['r2r_speedup']):.3f} " + r"\\")
    files["smt/rows.tex"] = "\n".join(lines + ["}"]) + "\n"
    return files
