"""Compare identical images within each compiler setting and identical work across settings."""
from decimal import Decimal as D
import json
import re

from replay_clocks import assemble, digest


BUILDS = ("o1", "o3", "runtime")
SHORT = ("tag", "mulflow")
RECEIPT = "7fab413eaa127cbb5b3916bc4ef897e82188708ae77994bdd2c0b645da5b5f6a"


def check(ok, case):
    if not ok:
        raise ValueError(case)


def index(records, *fields):
    out = {tuple(r[k] for k in fields): r for r in records}
    check(len(out) == len(records), "Duplicate observation")
    return out


def match(work, references):
    samples = index(work["points"], "build", "program")
    old = index(references, "build", "program")
    check(len(old) == 64 and old.keys() == samples.keys(), "ILP coverage")
    for key, r in samples.items():
        ref = old[key]
        check((r["issue1"], r["drain"], r["retired"], r["image"], r["trace"]) ==
              (ref["issue1_cycles"], ref["cycles"], ref["retired"],
               ref["image_sha256"], ref["trace_sha256"]), key)
        check(all(re.fullmatch("[0-9a-f]{64}", r[f]) for f in ("one_log", "d7_log", "counters")), key)
    code = {name for b, name in samples if b == "o3"}
    expected = {(b, n) for b in BUILDS for n in code} | {("o1", "rv32i_bench")}
    check(len(code) == 21 and expected == samples.keys(), "Unmatched source builds")
    return [r for r in samples.values() if r["program"] in code]


def diagnostic(work, references):
    probes = index(work["probes"], "program")
    check(set(probes) == {("4096",), ("32768",)} and len(references) == 2, "Independent streams")
    for item in references:
        r = probes[item["addi"],]
        check(r["retired"] == item["retired"] and r["drain"] == item["cycles"] and
              r["image"] == item["image_sha256"] and r["trace"] == item["trace_sha256"] and
              int(r["issue1"]) == int(item["addi"]) + 6, "ADDI")


def short(work, references):
    actual = index(work["short"], "core", "build")
    original = index(references, "core", "build")
    check(actual.keys() == original.keys() == {(c, b) for c in SHORT for b in BUILDS}, "CRC runs")
    for k, row in actual.items():
        ref = original[k]
        check(all(ref[f] == row[f] for f in ("retired", "cycles", "image", "trace")), k)
        check([ref["crc" + f] for f in ("list", "matrix", "state", "final")] ==
              ["e714", "1fd7", "8e3a", "e714"] and ref["seedcrc"] == "e9f5", k)
    return actual


def estimate(scope, core, build, count, retired, cycles, times):
    pair = times[core]
    record = dict(scope=scope, core=core, build=build, runs=count,
                  retired=retired, cycles=cycles, ipc=f"{D(retired)/cycles:.9f}")
    for run in ("first", "repeat"):
        for bound in ("r2r", "all"):
            name = run + "_" + bound
            period = pair[name + "_ps"]
            record[name + "_ps"] = period
            record[name + "_us"] = D(cycles) * period / 10**6
    return record


def render(base, read, csv_text):
    f = base / "replay/compiler.json"
    check(digest(f) == RECEIPT, "Compiler receipt")
    evidence = json.loads(f.read_bytes())
    check(evidence["fir"] == digest(base / "d7audit/fir.csv"), "FIR")
    check(evidence["crc"] == digest(base / "ilp/coremark.csv"), "Short CoreMark")
    diagnostic(evidence, read(base / "ilp/sanity.csv"))
    rows = match(evidence, read(base / "ilp/observations.csv"))
    cases = short(evidence, read(base / "ilp/coremark.csv"))
    for r in rows:
        if r["program"] == "coremark":
            for field in ("image", "trace", "retired"):
                check(r[field] == cases["tag", r["build"]][field], "Shared RV32I case")
                check(r[field] != cases["mulflow", r["build"]][field], "Separate Zmmul case")
    timing = assemble(base, read)
    detail, total = [], []
    formatted = [r"\newcommand{\CompilerRepeatRows}{%"]
    for build, label in zip(BUILDS, ("O1", "O3", "U"), strict=True):
        group = [r for r in rows if r["build"] == build]
        for r in group:
            for core in ("issue1", "drain"):
                detail.append(estimate(r["program"], core, build, 1, int(r["retired"]),
                                       int(r[core]), timing))
        retired = sum(int(r["retired"]) for r in group)
        line = [label, f"{retired:,}"]
        for core in ("issue1", "drain"):
            cycles = sum(int(r[core]) for r in group)
            rec = estimate("source21", core, build, len(group), retired, cycles, timing)
            total.append(rec)
            line += [f"{cycles:,}", f"{rec['repeat_r2r_us']/1000:.3f}"]
        formatted.append(" & ".join(line) + r"\\")
    formatted.extend(["}", r"\newcommand{\ShortRepeatRows}{%"])
    for core, label in zip(SHORT, ("Tag", "Flow32"), strict=True):
        line = [label, f"{timing[core]['repeat_r2r_ps']:.4f}"]
        for build in BUILDS:
            r = cases[core, build]
            rec = estimate("coremark1", core, build, 1, int(r["retired"]), int(r["cycles"]), timing)
            total.append(rec)
            line.append(f"{rec['repeat_r2r_us']:.2f}")
        formatted.append(" & ".join(line) + r"\\")
    formatted.append("}")
    return {"compiler_totals.csv": csv_text(total), "compiler_programs.csv": csv_text(detail),
            "compiler_rows.tex": "\n".join(formatted) + "\n"}
