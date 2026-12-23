"""Check the portable per-hart evidence before printing the SMT tables."""
from collections import Counter, defaultdict
import csv
from math import isclose
from pathlib import Path

HERE = Path(__file__).resolve().parent / "smt"
HARTS = (1, 2, 4)
LISTS = {
    "compute": ["aha-mont64", "crc32", "nettle-sha256", "nettle-aes"],
    "control": ["nsichneu", "huffbench", "statemate", "slre"],
    "data": ["nettle-aes", "sglib-combined", "nettle-sha256", "picojpeg"],
    "varied": ["coremark", "crc32", "nettle-aes", "nsichneu"],
}


def read():
    return {name: list(csv.DictReader((HERE / f"smt-{name}.csv").read_text().splitlines()))
            for name in ("harts", "batches", "work", "energy", "timing", "stages")}


def require(test, what):
    if not test:
        raise ValueError(f"SMT evidence mismatch: {what}")


def near(field, expected, row):
    require(isclose(float(row[field]), expected, rel_tol=2e-10, abs_tol=1e-12),
            (field, expected, row[field]))


def render(records, data):
    images = records["suites"]["rv32i"]["images"]
    single = records["designs"]["simul1"]
    solo = single["cycles"]
    require(solo == records["designs"]["drain"]["cycles"], "solo cycles")
    require(len(data["harts"]) == 202 and len(data["batches"]) == 94 and len(data["work"]) == 81,
            "run counts")
    jobs = defaultdict(list)
    for h in data["harts"]:
        jobs[h["batch"]].append(h)
    timing = {int(t["name"][-1]): t for t in data["timing"] if t["name"].startswith("simul")}
    stages = {(int(s["name"][-1]), s["group"]): s for s in data["stages"]}
    for n, t in timing.items():
        groups = [g for (k, _), g in stages.items() if n == k]
        require(sum(int(g["registers"]) for g in groups) == int(t["flops"]), "flop count")
        near("r2r", max(float(g["period_ps"]) for g in groups), t)
        for g in groups:
            delay = sum(float(g[f]) for f in ("cq_ps", "comb_ps", "setup_ps"))
            require(abs(float(g["period_ps"]) - delay) < 0.01, g["group"])
        for field, name in (("r2r_MHz", "r2r"), ("all_MHz", "overall")):
            near(field, 1e6 / float(t[name]), t)
    require(timing[1]["netlist_sha256"] == single["netlist_sha256"], "control netlist")
    near("r2r", 1000 - single["r2r_slack_ps"], timing[1])
    near("overall", 1000 - single["all_path_slack_ps"], timing[1])
    base = float(timing[1]["r2r"])
    batches = {b["batch"]: b for b in data["batches"]}
    require(jobs.keys() == batches.keys() and len(batches) == 94, "batch names")
    work = {(w["cohort"], int(w["harts"])): w for w in data["work"]}
    names = ["copies-" + k for k in images] + ["mix-" + k for k in LISTS]
    for n in HARTS:
        period = float(timing[n]["r2r"])
        copies = []
        for label in names + ["suite"]:
            if label == "suite":
                subset = copies
            elif label.startswith("copies-"):
                subset = [batches[f"{label}-{n}"]]
                copies.extend(subset)
            else:
                subset = [batches[f"{label}-{n}-{i}"] for i in range(0, 4, n)]
            mix = label.startswith("mix-")
            repeat = 1 if mix else 4 // n
            sequence = []
            duration = 0
            for b in subset:
                harts = jobs[b["batch"]]
                require([int(h["hart"]) for h in harts] == list(range(n)), "hart IDs")
                c = max(int(h["cycles"]) for h in harts)
                near("cycles", c, b)
                near("retired", sum(int(h["retired"]) for h in harts), b)
                near("aggregate_ipc", int(b["retired"])/c, b)
                near("mixed_fraction", int(b["mixed"])/c, b)
                near("contested_fraction", int(b["contested"])/c, b)
                progress = []
                for h in harts:
                    k, end = h["name"], int(h["cycles"])
                    sequence.append(k)
                    ref = images[k]
                    require((h["trace"], h["image_sha256"], int(h["result"]), int(h["retired"])) ==
                            (ref["trace"], ref["sha256"], ref["expected"], ref["retired"]), k)
                    if n == 1:
                        require(end == solo[k], "control duration")
                    progress.append(solo[k]/end)
                    near("ipc", ref["retired"]/end, h)
                    near("added_cycles", end - solo[k], h)
                    near("time_slowdown", end*period/(solo[k]*base), h)
                    near("MIPS", ref["retired"]*1e6/(end*period), h)
                    if label != "suite":
                        near("projected_finish_cycle", duration+end, h)
                near("jain", sum(progress)**2/(n*sum(x*x for x in progress)), b)
                near("max_time_slowdown", period/base/min(progress), b)
                duration += c
            expected = LISTS[label[4:]] if mix else (list(images) if label == "suite" else [label[7:]])
            require((sequence if mix else Counter(sequence)) ==
                    (expected if mix else Counter(expected*n)), label)
            w = work[label, n]
            cycles = duration * repeat
            retired = sum(images[k]["retired"] for k in sequence)*repeat
            near("jobs", len(sequence)*repeat, w)
            near("cycles", cycles, w)
            near("retired", retired, w)
            near("aggregate_ipc", retired/cycles, w)
            near("r2r_ms", cycles*period/1e9, w)
            near("all_ms", cycles*float(timing[n]["overall"])/1e9, w)
            near("r2r_speedup", sum(solo[k] for k in sequence)*base/(duration*period), w)
            near("MIPS", retired*1e6/(cycles*period), w)
            near("min_batch_jain", min(float(b["jain"]) for b in subset), w)
            near("max_time_slowdown", max(float(b["max_time_slowdown"]) for b in subset), w)
            for field, count, factor in (("issue_util", "issued", 4), ("mixed_fraction", "mixed", 1),
                                         ("contested_fraction", "contested", 1)):
                near(field, sum(int(b[count]) for b in subset)/(factor*duration), w)
    energy = {(int(e["harts"]), e["workload"]): e for e in data["energy"]}
    require(len(energy) == 6, "pilot count")
    for (n, k), e in energy.items():
        near("cycles", int(batches[f"copies-{k}-{n}"]["cycles"]), e)
        near("period_ps", 2000, e)
        near("nJ_per_job", 2*int(e["cycles"])*float(e["total_W"])/n, e)

    lines = ["% Generated by summary.py from smt/ and records.json."]

    def table(command, rows):
        lines.append("\\newcommand{\\" + command + "}{%")
        lines.extend(" & ".join(map(str, row)) + r" \\" for row in rows)
        lines.append("}")

    def num(row, key, places, scale=1):
        return f"{float(row[key])*scale:,.{places}f}"

    def rate(n, key, places=3):
        return num(work["suite", n], key, places)

    table("SmtWorkRows", [
        [n, 4, 12, n*32, rate(n, "aggregate_ipc"), num(timing[n], "r2r_MHz", 1),
         num(timing[n], "all_MHz", 1), rate(n, "cycles", 0), rate(n, "r2r_ms"), rate(n, "r2r_speedup")]
        for n in HARTS])
    table("SmtCostRows", [
        [n, num(timing[n], "um2", 0), rate(n, "MIPS", 1), rate(n, "MIPS_per_mm2", 0),
         num(work["suite", n], "issue_util", 1, 100), num(work["suite", n], "mixed_fraction", 2, 100),
         num(work["suite", n], "contested_fraction", 1, 100), rate(n, "max_time_slowdown")]
        for n in HARTS])
    table("SmtMixRows", [
        [label.title(), *(num(work["mix-"+label, n], "r2r_ms", 3) for n in HARTS),
         num(w, "aggregate_ipc", 3), num(w, "mixed_fraction", 1, 100), num(w, "min_batch_jain", 4),
         num(w, "max_time_slowdown", 3), num(w, "r2r_speedup", 3)]
        for label in LISTS for w in [work["mix-"+label, 4]]])
    table("SmtJobRows", [
        [h["hart"], h["name"], num(h, "cycles", 0), num(h, "added_cycles", 0),
         num(h, "ipc", 3), num(h, "time_slowdown", 3)] for h in jobs["mix-compute-4-0"]])
    table("SmtStageRows", [
        [n, *(num(stages[n, k], "period_ps", 1) for k in ("grants", "operands", "commit", "trap", "write")),
         num(timing[n], "overall", 1)] for n in HARTS])
    table("SmtEnergyRows", [
        [n, *(num(energy[n, k], "nJ_per_job", 1) for k in ("rv32i_bench", "dhrystone"))]
        for n in HARTS])
    return "\n".join(lines) + "\n"
