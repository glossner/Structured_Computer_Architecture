"""Check the early RV64 whole-program comparison and regenerate the paired tables."""
import argparse
import csv
from decimal import Decimal as D
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re

import compare_blocks

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
GUESTS = 22
RETIREMENTS = 54_836_398


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    with path.open(newline="") as src:
        return list(csv.DictReader(src))


def csv_text(rows):
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def by(rows, key):
    result = {row[key]: row for row in rows}
    require(len(rows) == len(result), f"Repeated {key}")
    return result


def pins():
    config = json.loads((HERE / "pins.json").read_text())
    tools = json.loads((BASE.parent / "chapter19/replay/inputs.json").read_text())
    for key in ("tool_lock", "mapped_inputs"):
        require(tools[key] == config[key], f"Different Chapter 19 and 20 {key}")
    for file in ("runs.csv", "summary.csv", "mapping.csv"):
        require(sha256((BASE / file).read_bytes()).hexdigest() == config["inputs"][file],
                f"Changed original {file}")
    return config


def check_trace(check, guests, runs):
    programs = by(runs, "program")
    name = check["name"]
    require(len(guests) == GUESTS and programs.keys() == guests.keys(), f"{name} cohort")
    for key, row in programs.items():
        ref = guests[key]
        require(row["elf_sha256"] == ref["image"] and row["retired"] == ref["retired"],
                f"Wrong image or retirement count for {key}")
        require(ref["reference"] == ref["old_reference"] and
                re.fullmatch("[a-f0-9]{64}", ref["reference"]), f"Spike log for {key}")
    ordered = [programs[k] for k in sorted(programs)]
    require(sha256(csv_text(ordered).encode()).hexdigest() == check["runs_sha256"],
            f"{name} counters")
    retired = sum(int(row["retired"]) for row in runs)
    cycles = sum(int(row["cycles"]) for row in runs)
    require(retired == RETIREMENTS == int(check["retired"]) and cycles == int(check["cycles"]),
            f"Wrong {name} totals")
    return retired, cycles


def verify_gate(check, control):
    for key in ("act_sha256", "gate_sha256", "previous_rtl", "rtl_sha256",
                "netlist_sha256", "runs_sha256"):
        require(re.fullmatch("[a-f0-9]{64}", check[key]), key)
    require(int(check["signatures"]) == 2 * 159 and
            all(check[k] == control[k] for k in ("act_sha256", "gate_sha256")),
            "Architectural cases or wait settings differ")
    for boundary in ("r2r", "all"):
        period = D(check[boundary + "_ps"])
        require(period > 0 and abs(D(check[boundary + "_MHz"]) - 10**6 / period)
                <= D("0.000001"), f"{boundary} period and frequency")
        endpoints = json.loads(check[boundary + "_path"])
        require(len(endpoints) == 2 and all(endpoints), f"Missing {boundary} endpoints")
    require(D(check["all_ps"]) == max(D(check["r2r_ps"]), D(check["interface_ps"])),
            "Unrestricted timing")


def observer(rows, control):
    """The exit-loop-only trial ran on Cache. Empty cells are deliberate."""
    original = by(read(BASE / "mapping.csv"), "name")
    targets = {"Cache": "hierarchy", "ReadPair": "read-pair"}
    require(len(rows) == 4 and {(r["name"], r["wait"]) for r in rows} ==
            {(name, w) for name in targets for w in ("0", "5")}, "Cache cases")
    for name, target in targets.items():
        pair = [r for r in rows if r["name"] == name]
        for key in ("rtl", "prior", "sim", "archive"):
            digests = {r[key] for r in pair}
            require(len(digests) == 1 and re.fullmatch("[a-f0-9]{64}", pair[0][key]),
                    "Changed object or RTL between waits")
        for r in pair:
            require(r["target"] == target and r["top"] == "Spatial" and
                    r["revision"] == original[name]["revision"], "Different cache design")
            require(r["corpus"] == control["act_sha256"] and
                    r["results"] == control["gate_sha256"], "Changed signatures")
            require(r["loop_manifest"] ==
                    "cd9db3983b84dc0a6679eb90766ff8e2a93d733ffcf3adbc3d5f26aef7bbf051"
                    and int(r["ack_events"]) >= 159 and
                    (int(r["loop_events"]) >= 159 if name == "Cache" else r["loop_events"] == ""),
                    "Missing exit event checks")
            delay = [int(r["delay" + str(i)]) for i in range(5)]
            require(delay == ([159, 0, 0, 0, 0] if r["wait"] == "0" else [150, 6, 1, 1, 1])
                    and sum(delay) == int(r["ack"]), "Bank drain clocks")
            require(r["loop_only"] == (str(delay[0]) if name == "Cache" else "") and
                    int(r["original"]) == (0 if r["wait"] == "0" else 2),
                    "Unexpected exit comparison")


def cache_comparison(checks, observations, guests, runs):
    """Use the signature-tested binaries, without assigning them a mapped clock."""
    require(checks.keys() == {"Cache", "ReadPair"}, "Cache controls")
    group = {}
    for name, check in checks.items():
        signatures = [r for r in observations if r["name"] == name]
        require(len(signatures) == 2 and all(r["sim"] == check["sim"] and
                r["revision"] == check["revision"] for r in signatures),
                "Cache simulator mismatch")
        require(check["harts"] == "1" and check["beat_clocks"] == "8", "Cache setup")
        inputs = [r for r in runs if r["name"] == name]
        check_trace(check, guests, inputs)
        group[name] = by(inputs, "program")
    events = {}
    for name, a in group["Cache"].items():
        b = group["ReadPair"][name]
        changes = {k for k in a if a[k] != b[k]}
        require(changes <= {"name", "cycles", "secondaryHits", "contended", "splitCycles"},
                "Different cache traffic")
        events[name] = (int(b["secondaryHits"]), int(a["cycles"]) - int(b["cycles"]))
    return events


def comparison(checks, guests):
    previous = by(read(BASE / "mapping.csv"), "name")
    summary = by(read(BASE / "summary.csv"), "name")
    original = read(BASE / "runs.csv")
    rows, times = [], []
    require("Control" in checks, "Missing single-issue control")
    for name, check in checks.items():
        point = previous[name]
        require(point["revision"] == check["revision"] and point["r2r_ps"],
                f"{name} source or boundary")
        verify_gate(check, checks["Control"])
        inputs = [r for r in original if r["name"] == name]
        n, clocks = check_trace(check, guests, inputs)
        require(int(summary[name]["cycles"]) == clocks and int(summary[name]["retired"]) == n,
                f"{name} published totals")
        limits = dict(prior=D(point["r2r_ps"]), replay=D(check["r2r_ps"]),
                      prior_all=D(point["all_ps"]), replay_all=D(check["all_ps"]))
        r = dict(name=name, retired=n, cycles=clocks, ipc=f"{D(n)/clocks:.8f}",
                 prior_um2=point["area_um2"], replay_um2=check["area_um2"])
        for label, ps in limits.items():
            r[label + "_ps"] = ps
            r[label + "_MHz"] = f"{10**6 / ps:.6f}"
            r[label + "_ms"] = ps * clocks / 10**9
        rows.append(r)
        for item in inputs:
            c = int(item["cycles"])
            times.append(dict(name=name, program=item["program"], cycles=c,
                              **{k + "_us": ps * c / 10**6 for k, ps in limits.items()}))
    return rows, times


def units(now):
    labels = dict(IntegerLane="Integer ALU", ProductLane="Multiply",
                  QuotientLane="Divide", FloatingLane="FP lane",
                  FmaPipe="FP multiply-add", Sv39="Sv39")
    original = by(read(BASE / "units.csv"), "name")
    require(original.keys() == now.keys() == labels.keys(), "Unit inventory")
    tex = ["% Generated by compare_tools.py"]
    for name, label in labels.items():
        a, b = original[name], now[name]
        require(a["revision"] == b["revision"] and b["prior_rtl"] == b["normalized"],
                f"Different unit {name}")
        for key in ("rtl_sha256", "prior_rtl", "netlist_sha256"):
            require(re.fullmatch(r"[0-9a-f]{64}", b[key]), key)
        for point in (a, b):
            require(bool(point["r2r_ps"]) == (name != "IntegerLane"),
                    f"{name} register boundary")
            require(D(point["all_ps"]) >= D(point["r2r_ps"] or "0") and
                    D(point["all_ps"]) > 0 and D(point["area_um2"]) > 0, name)
        if b["r2r_ps"]:
            require(max(D(b["r2r_ps"]), D(b["interface_ps"])) == D(b["all_ps"]),
                    f"{name} all paths")

        def show(r, key):
            return f"{D(r[key]):,.2f}" if r[key] else "---"

        values = [show(point, key) for key in ("r2r_ps", "all_ps", "area_um2")
                  for point in (a, b)]
        tex.append(" & ".join([label] + values) + r"\\")
    return row_macro("Unit", tex)


def row_macro(name, tex):
    return "\n".join([tex[0], r"\newcommand{\Summit" + name + "ReplayRows}{%",
                      *tex[1:], "}", ""])


def windows(rows, programs):
    """Changing the window must leave the individual cycle observations intact."""
    selected = [x for x in rows if x["name"] in ("W160", "W320", "W640")]
    names = [x["name"] for x in selected]
    require(names in (["W160", "W320"], ["W160", "W320", "W640"]),
            "Window cohort")
    tex = ["% Generated by compare_tools.py"]
    reference = None
    for result in selected:
        name = result["name"]
        items = [x for x in programs if x["name"] == name]
        clocks = {x["program"]: int(x["cycles"]) for x in items}
        if reference is None:
            reference = clocks
        require(len(clocks) == len(items) == GUESTS and clocks == reference,
                f"Window program cycles for {name}")
        require(sum(clocks.values()) == int(result["cycles"]), f"Window totals for {name}")
        require(result["replay_ps"] == result["replay_all_ps"],
                f"Interface limits the window experiment for {name}")
        full = sum(int(x["robFull"]) for x in items)
        tex.append(f"{name} & {full:,} & {D(result['replay_um2']):,.0f} & "
                   f"{result['prior_ps']:,.2f} & {result['replay_ps']:,.2f} & "
                   f"{result['prior_ms']:,.2f} & {result['replay_ms']:,.2f} " + r"\\")
    return row_macro("Window", tex)


def system_rows(rows):
    designs = by(rows, "name")
    complete = by(read(BASE / "summary.csv"), "name")
    require(designs.keys() == complete.keys() - {"Cache", "ReadPair"},
            "Whole-program timing coverage")
    out = ["% Generated by compare_tools.py", r"\newcommand{\SummitReplaySystemRows}{%"]
    for name in complete:
        if name not in designs:
            continue
        r = designs[name]
        ratio = designs["Control"]["replay_ms"] / r["replay_ms"]
        out.append(f"{name} & {r['replay_ps']:,.2f} & {D(r['replay_MHz']):,.2f} & "
                   f"{D(r['replay_um2']):,.0f} & {r['prior_ms']:,.2f} & "
                   f"{r['replay_ms']:,.2f} & {r['replay_all_ms']:,.2f} & {ratio:.3f} " + r"\\")
    out.append("}")
    return "\n".join(out) + "\n"


def generate():
    pins()
    observer(read(HERE / "observer.csv"), by(read(HERE / "checks.csv"), "name")["Control"])
    cache_comparison(by(read(HERE / "cache_guests.csv"), "name"), read(HERE / "observer.csv"),
                     by(read(HERE / "guests.csv"), "program"), read(BASE / "runs.csv"))
    rows, times = comparison(by(read(HERE / "checks.csv"), "name"),
                             by(read(HERE / "guests.csv"), "program"))
    tex = ["% Generated by compare_tools.py"]
    for r in rows:
        if r["name"] not in ("Control", "Cut", "Capture"):
            continue
        tex.append(f"{r['name']} & {r['cycles']:,} & {D(r['ipc']):.3f} & "
                   f"{r['prior_ps']:,.2f} & {r['replay_ps']:,.2f} & "
                   f"{r['prior_ms']:,.2f} & {r['replay_ms']:,.2f} " + r"\\")
    return {"block_rows.tex": compare_blocks.panel(read, by),
            "window_rows.tex": windows(rows, read(BASE / "runs.csv")),
            "unit_rows.tex": units(by(read(HERE / "units.csv"), "name")),
            "system_rows.tex": system_rows(rows),
            "paired.csv": csv_text(rows), "times.csv": csv_text(times),
            "comparison_rows.tex": row_macro("Serial", tex)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, content in generate().items():
        if args.check:
            require((HERE / name).read_text() == content, f"Regenerate {name}")
        else:
            (HERE / name).write_text(content)
