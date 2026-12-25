"""Reconcile D7 retirements against both compiler cohorts and matched STA."""
import csv
from decimal import Decimal as D
from io import StringIO
from pathlib import Path
from statistics import geometric_mean as gm

from call_tables import paths

HERE = Path(__file__).resolve().parent
LABEL = {"drain": "D7", "stream": "Stream", "sustained": "Sustained"}


def check(ok, name):
    if not ok:
        raise ValueError(f"Inconsistent retirement evidence for {name}")


def read():
    tables = {}
    for name in ("timing", "stages", "suite", "controls", "timeline", "observer", "memory"):
        with (HERE / "retirement" / (name + ".csv")).open() as f:
            tables[name] = list(csv.DictReader(f))
    with (HERE / "ilp/observations.csv").open() as f:
        tables["reference"] = [r for r in csv.DictReader(f) if r["build"] in ("o1", "o3")]
    return tables


def index(rows, *keys):
    by_key = {tuple(r[k] for k in keys): r for r in rows}
    check(len(by_key) == len(rows), keys)
    return by_key


def text(rows):
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def render(records, data):
    images = records["suites"]["rv32i"]["images"]
    design = records["designs"]
    reference = index(data["reference"], "build", "program")
    runs = index(data["suite"], "core", "build", "name")
    times = index(data["timing"], "core")
    stages = index(data["stages"], "core", "group")
    obs = index(data["observer"], "core", "name")
    controls = index(data["controls"], "core", "count")
    trace = index(data["timeline"], "core", "cycle")
    memory = index(data["memory"], "core")
    check(set(memory) == {(c,) for c in LABEL}, "directed memory cohort")
    check(set(reference) == {("o1", n) for n in images} |
          {("o3", n) for n in images if n != "rv32i_bench"}, "compiler cohorts")
    check(set(runs) == {(c, b, n) for c in LABEL for b, n in reference}, "runs")
    check(set(obs) == {(c, n) for c in ("drain", "sustained") for n in images}, "observer")
    check(set(times) == {(c,) for c in LABEL} and set(controls) ==
          {(c, n) for c in LABEL for n in ("64", "4096", "32768")} and
          set(trace) == {(c, str(i)) for c in LABEL for i in range(1, 34)}, "control cohorts")
    check({c for c, g in stages} == set(LABEL), "unexpected mapping")
    lines = ["% Derived by summary.py from the D7 retirement evidence."]
    cycles, sample, timing, programs, totals, idle = [], [], [], [], [], []
    for core, label in LABEL.items():
        t = times[core,]
        mixed = memory[core,]
        fields = "issue_pair blocked store load consumer_issue prefix row2 row3 branch cleanup"
        check([int(mixed[k]) for k in fields.split()] == [15, 6, 27, 29, 31, 37] +
              ([39, 41, 43, 44] if core == "drain" else [38, 39, 40, 41]), "blocked store")
        groups = {name: g for (c, name), g in stages.items() if c == core}
        paths(design[core], t, groups)
        period = D(t["r2r"])
        check(max(D(t[k]) for k in ("inputs", "outputs", "through", "r2r")) == D(t["overall"]),
              "interface")
        timing.append([label] + [f"{D(groups[g]['period_ps']):.2f}" for g in
                      ("done", "bank", "queue", "grants", "rob")] +
                      [f"{period:.3f}", f"{D(t['um2']):,.0f}"])
        count, widths = 0, []
        for cycle in range(1, 34):
            r = trace[core, str(cycle)]
            pcs = [int(s, 16) for s in r["retire_pcs"].split(",") if s and s != "-"]
            check(pcs == [0x80000000 + 4 * (count + i) for i in range(len(pcs))], "control PCs")
            count += len(pcs)
            widths.append(len(pcs))
        check(widths[12:24] == {"drain": [4, 0] * 6, "stream": [4] * 7 + [0] * 4 + [4],
                                "sustained": [4] * 12}[core], "first twelve retirement cycles")
        cycles.append([label] + list(map(str, widths[12:24])))
        for n in ("4096", "32768", "64"):
            r = controls[core, n]
            check(all(r[k] == controls["drain", n][k] for k in ("image_sha256", "trace_sha256"))
                  and int(r["retired"]) == int(n) + 3, "control stream")
        short, long, raw = [int(controls[core, n]["cycles"]) for n in ("4096", "32768", "64")]
        streak = int(controls[core, "32768"]["longest4"])
        check(streak == {"drain": 1, "stream": 7, "sustained": 8192}[core], "streak")
        sample.append([label, f"{short:,}", f"{long:,}", f"{28672/(long-short):.3f}",
                       f"{streak:,}", f"{long*period/10**6:.3f}", str(raw)])
        for (build, name), ref in sorted(reference.items()):
            r = runs[core, build, name]
            n, c = int(r["retired"]), int(r["cycles"])
            check(all(r[k] == ref[j] for k, j in [("image_sha256", "image_sha256"),
                  ("trace", "trace_sha256"), ("retired", "retired"), ("result", "expected")])
                  and 0 < c <= int(ref["limit"]), (core, build, name))
            check(core != "drain" or c == int(ref["cycles"]), "D7 control")
            check(build != "o1" or (c == design[core]["cycles"][name] and
                  r["trace"] == images[name]["trace"]), "cumulative case")
            widths = [int(r[f"group{i}"]) for i in range(5)]
            check(sum(widths) == c and sum(i*m for i, m in enumerate(widths)) == n, "retirement")
            us = period * c / 10**6
            base_us = D(times["drain",]["r2r"]) * int(ref["cycles"]) / 10**6
            programs.append(dict(core=core, build=build, program=name, retired=n, cycles=c,
                                 ipc=f"{n/c:.9f}", r2r_us=f"{us:.10f}",
                                 all_us=f"{D(t['overall'])*c/10**6:.10f}",
                                 speedup_vs_d7=f"{base_us/us:.9f}"))
            if (core, name) in obs and build == "o1":
                x = obs[core, name]
                sums = lambda key, end: sum(int(x[key + str(i)]) for i in range(end))
                check(sums("idle", 6) == widths[0] and x["idle0"] == r["recoveryBubbles"] and
                      sums("front", 5) == sums("issue", 5) == c and
                      sums("ready", 5) + int(r["redirects"]) == c, "observer accounting")
                if core == "sustained":
                    check(0 <= int(x["exchanges"]) <= int(x["promises"]) <= c-widths[0],
                          "full-row exchange")
                    # A completed row contributes one final retirement
                    # edge. Its earlier nonempty edges are partial groups.
                    before = obs["drain", name]
                    check(int(x["idle0"]) == int(before["idle0"]) == 13 * int(r["redirects"]) and
                          x["idle2"] == before["idle2"] and x["idle3"] == before["idle3"],
                          "unaffected retirement gaps")
                    saved = int(before["idle1"]) - int(x["idle1"])
                    extra = sum(int(x[k]) - int(before[k]) for k in ("idle4", "idle5", "partial"))
                    check(saved == int(x["promises"]) and int(ref["cycles"]) - c == saved - extra,
                          "cycle accounting")
        for build, size in (("o1", 22), ("o1", 21), ("o3", 21)):
            group = [r for r in programs if r["core"] == core and r["build"] == build and
                     (size == 22 or r["program"] != "rv32i_bench")]
            check(len(group) == size, "cohort")
            n, c = [sum(r[k] for r in group) for k in ("retired", "cycles")]
            base = sum(int(reference[build, r["program"]]["cycles"]) for r in group)
            ratios = [int(reference[build, r["program"]]["cycles"]) / r["cycles"] for r in group]
            gm_speed = gm(ratios) * float(D(times["drain",]["r2r"])/period)
            totals.append(dict(core=core, build=build, images=size, retired=n, cycles=c,
                               weighted_ipc=f"{n/c:.9f}", gm_ipc=f"{gm(r['retired']/r['cycles'] for r in group):.9f}",
                               r2r_ms=f"{c*period/10**9:.10f}", all_ms=f"{c*D(t['overall'])/10**9:.10f}",
                               speedup_vs_d7=f"{base*D(times['drain',]['r2r'])/(c*period):.9f}",
                               gm_speedup_vs_d7=f"{gm_speed:.9f}"))
    suite = [[LABEL[r["core"]], r["build"].upper(), str(r["images"]), f"{r['cycles']:,}",
              f"{float(r['weighted_ipc']):.4f}", f"{float(r['gm_ipc']):.4f}",
              f"{D(r['r2r_ms']):.3f}", f"{D(r['speedup_vs_d7']):.3f}"] for r in totals]
    for i, title in enumerate(("Some retirement", "Redirect recovery", "Discarded snapshot",
                               "No live head", "Head awaiting issue", "Head in flight", "Complete, awaiting snapshot")):
        line = [title]
        for core in ("drain", "sustained"):
            clocks = sum(design[core]["cycles"].values())
            amount = (clocks - sum(int(runs[core, "o1", n]["group0"]) for n in images) if i == 0
                      else sum(int(obs[core, n][f"idle{i-1}"]) for n in images))
            pct = amount * 100 / clocks
            line += [f"{amount:,}", f"{pct:.2f}" if pct >= .01 else "$<0.01$"]
        idle.append(line)
    for name, table in (("Trace", cycles), ("Peak", sample), ("Timing", timing),
                        ("Runs", suite), ("Idle", idle)):
        lines.append(r"\newcommand{\Retire" + name + "Rows}{%")
        lines.extend(" & ".join(r) + r" \\" for r in table)
        lines.append("}")
    return {"retirement.tex": "\n".join(lines) + "\n",
            "retirement/programs.csv": text(programs), "retirement/totals.csv": text(totals)}
