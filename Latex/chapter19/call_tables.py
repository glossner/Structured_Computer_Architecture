"""Check the single-hart D7 pair census and derive the two call tables."""
import csv
from decimal import Decimal as D
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "calls"
CORES = {"drain": "D7", "fusion": "F1", "fusion2": "F2"}


def read():
    return {k: list(csv.DictReader((ROOT / (k + ".csv")).read_text().splitlines()))
            for k in ("census", "suite", "controls", "timing", "stages")}


def check(ok, context):
    if not ok:
        raise ValueError(f"Inconsistent fusion evidence for {context}")


def index(rows, *fields):
    table = {tuple(r[k] for k in fields): r for r in rows}
    check(len(table) == len(rows), fields)
    return table


def metrics(row, timing, counter="fusedCalls"):
    n, c, m, pairs, grants, fetch = (int(row[k]) for k in
        ("retired", "cycles", "macros", counter, "issued", "fetchEdges"))
    check(0 < fetch <= c and 0 < grants <= 4*c and n == m+pairs and 0 <= pairs <= m, row)
    expected = dict(ipc=D(n)/c, macro_ipc=D(m)/c, slot_fraction=D(grants)/(4*c),
                    fetch_fraction=D(fetch)/c, r2r_us=c*D(timing["r2r"])/10**6,
                    all_us=c*D(timing["overall"])/10**6)
    for field, value in expected.items():
        check(abs(value-D(row[field])) <= D("0.000000001"), field)


def paths(design, timing, groups):
    for k in ("rtl_sha256", "netlist_sha256", "cells", "flops"):
        check(timing[k] == str(design[k]), k)
    check(D(timing["um2"]) == D(str(design["area_um2"])), "area")
    for report, prefix in (("r2r", "r2r"), ("overall", "all_path")):
        check(D(timing[report]) == 1000-D(str(design[prefix+"_slack_ps"])) and
              timing[report+"_from"] == design[prefix+"_start"] and
              timing[report+"_to"] == design[prefix+"_end"], prefix)
    for g in groups.values():
        delay = sum(D(g[k]) for k in ("cq_ps", "comb_ps", "setup_ps"))
        # Each cell increment, clock-to-Q, setup and slack is rounded to 0.0001 ps.
        rounding = (int(g["levels"])+3) * D("0.00005")
        check(abs(delay-D(g["period_ps"])) <= rounding and
              D(g["period_ps"])-D("666.667") == D(g["excess_ps"]), g["group"])
    worst = max(groups.values(), key=lambda g: D(g["period_ps"]))
    check(sum(int(g["registers"]) for g in groups.values()) == design["flops"] and
          D(worst["period_ps"]) == D(timing["r2r"]) and
          (worst["launch"], worst["capture"]) == (timing["r2r_from"], timing["r2r_to"]), "paths")


def render(records, data):
    images = records["suites"]["rv32i"]["images"]
    census = index(data["census"], "name")
    suite = index(data["suite"], "core", "name")
    timing = index(data["timing"], "core")
    stages = index(data["stages"], "core", "group")
    check(set(census) == set(product(images)) and set(timing) == set(product(CORES)) and
          set(suite) == set(product(CORES, images)) and {c for c, _ in stages} == CORES.keys(),
          "missing or extra cases")
    for (name,), r in census.items():
        check(r["trace"] == images[name]["trace"] and int(r["retired"]) == images[name]["retired"]
              and all(int(r[k]) == 0 for k in "staticLui staticAuipc staticFar lui auipc far cross16".split()),
              name)
    for field, total in (("jalLink", 2846521), ("jalr", 2867763)):
        check(sum(int(r[field]) for r in census.values()) == total, field)
    for (core, name), r in suite.items():
        ref = images[name]
        check(r["trace"] == ref["trace"] and r["image_sha256"] == ref["sha256"] and
              int(r["cycles"]) == records["designs"][core]["cycles"][name] and
              int(r["retired"]) == ref["retired"] and int(r["result"]) == ref["expected"] and
              int(r["fusedCalls"]) == 0, (core, name))
        for k in ("cycles", "fetchEdges", "issued", "allocations", "redirects"):
            check(r[k] == suite["drain", name][k], k)
        metrics(r, timing[core,])
    for field, total in (("cycles", 495877773), ("issued", 423109793), ("fetchEdges", 346423979)):
        check(sum(int(suite["drain", name][field]) for name in images) == total, field)

    out = [r"% Derived by summary.py from calls/ and records.json.", r"\newcommand{\CallPathRows}{%"]
    for core, label in CORES.items():
        groups = {g: row for (c, g), row in stages.items() if c == core}
        t = timing[core,]
        design = records["designs"][core]
        paths(design, t, groups)
        check(("linkPlans" in groups) == (core != "drain"), "link plan")
        cells = [label] + [f"{D(groups[g]['period_ps']):.2f}" if g in groups else "---"
                           for g in ("grants", "linkPlans", "rob")]
        cells += [f"{D(t['r2r']):.4f}", f"{int(t['flops']):,}", f"{D(t['um2']):,.1f}",
                  f"{sum(design['cycles'].values())*D(t['r2r'])/10**9:.3f}"]
        out.append(" & ".join(cells) + r" \\")
    out.extend(["}", r"\newcommand{\CallLoopRows}{%"])
    controls = index(data["controls"], "image", "wait", "core")
    # LUI, AUIPC, pairs that fit a packet, original retired instructions.
    expected = {"pairs": (4, 2, 5, 51), "no-relax": (512, 512, 1024, 4621), "relax": (512, 0, 512, 4109)}
    check(set(controls) == set(product(expected, ("0", "6"), CORES)), "directed controls")
    check(len({controls[image, "0", "drain"]["sha256"] for image in expected}) == 3, "control images")
    for (image, wait, core), r in controls.items():
        lui, auipc, fused, n = expected[image]
        check(r["sha256"] == controls[image, "0", "drain"]["sha256"] and
              (int(r["lui"]), int(r["auipc"]), int(r["far"]), int(r["retired"])) == (lui, auipc, 0, n)
              and int(r["fusedCalls"]) == (0 if core == "drain" else fused)
              and r["redirects"] == controls[image, wait, "drain"]["redirects"], image)
        metrics(r, timing[core,])
        if core == "fusion2":
            check(all(r[k] == controls[image, wait, "fusion"][k] for k in
                      ("cycles", "issued", "fetchEdges", "allocations")), "F2 counters")
    for image, link in (("no-relax", "Off"), ("relax", "On")):
        for core, label in CORES.items():
            r = controls[image, "0", core]
            cells = [link, label] + [f"{int(r[k]):,}" for k in
                ("retired", "fusedCalls", "macros", "cycles", "fetchEdges", "issued")]
            cells += [f"{D(r[k]):.4f}" for k in ("ipc", "r2r_us")]
            out.append(" & ".join(cells) + r" \\")
    return "\n".join(out + ["}", ""])
