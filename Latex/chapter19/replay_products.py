"""Reconcile fresh program observations against the historical Zmmul inputs and both maps."""
import argparse
import csv
from decimal import Decimal as D
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re

from replay_clocks import assemble


BASE = Path(__file__).resolve().parent
FULL = {"d7mul": "shared", "mul4": "local", "mulflow": "flow/flow",
        "muladd": "flow/pair", "flow64": "flow/flow64", "pair64": "flow/pair64"}
PILOT = {"mul4a": "1", "mul4b": "2"}
DISPLAY = ("Shared", "Local C", "Flow", "Pair", "Flow64", "Pair64")
FIELDS = ("mulsi muldi helper_cond helper_jumps hw_mul hw_mulh hw_mulhsu hw_mulhu "
          "branches jumps loads stores name opt isa sha256 retired text expected tohost limit "
          "trace_sha256 cycles issued redirects robFull memConflict").split()
KERNEL = ("kernel_start_exclusive kernel_end kernel_cycles kernel_retired kernel_mulsi "
          "kernel_branches kernel_mul verified_outputs").split()


def check(ok, label):
    if not ok:
        raise ValueError(label)


def sha(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def digest(records):
    data = json.dumps(records, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(data.encode()).hexdigest()


def expected(row):
    def typed(k):
        if k in ("name", "opt", "isa", "sha256", "trace_sha256"):
            return row[k]
        if k == "text" and row[k] == "" and row["name"] == "dsp":
            return None
        return int(row[k])

    return {k: typed(k) for k in FIELDS + (KERNEL if row["name"] == "fir" else [])}


def load_cases(base, read):
    original = base / "products"
    result = {}
    for key, table in FULL.items():
        cases = {}
        for row in read(original / (table + ".csv")):
            if row["isa"] == "rv32i_zmmul":
                name = row["opt"] + "/" + row["name"]
                check(name not in cases, name)
                cases[name] = expected(row)
        check(len(cases) == 45, key)
        result[key] = cases
    for key, trial in PILOT.items():
        cases = {}
        for r in read(original / "pilots.csv"):
            if r["trial"] == trial:
                name = r["opt"] + "/" + r["name"]
                case = result["mul4"][name]
                check(name not in cases and case["cycles"] == int(r["cycles"]) and
                      case["retired"] == int(r["retired"]), name)
                cases[name] = case.copy()
        check(len(cases) == 7, key)
        result[key] = cases
    return result


def recount(root, key, cases):
    """Call only after compare_lanes.py has checked the binaries and retirement streams."""
    folder = root / key
    measured = {}
    executables = set()
    for name in cases:
        stem = folder / name / "z"
        code = json.loads((stem / "matched.json").read_bytes())
        check(sha(stem / "code.bin") == code["sha256"], name)
        check(code == cases[name], (key, name))
        if code["name"] in ("fir", "dsp"):
            check(sha(stem / "rtl.raw") == code["trace_sha256"], name)
        executables.add((stem / "sim.sha256").read_text().strip())
        measured[name] = code
    check(len(executables) == 1, f"{key} executable")
    return dict(cases=len(measured), digest=digest(measured), sim=executables.pop())


def compare(cases, receipts):
    check(receipts.keys() == cases.keys() == FULL.keys() | PILOT.keys(), "Missing product trial")
    for core, group in cases.items():
        r = receipts[core]
        check(len(group) == r["cases"] == (7 if core in PILOT else 45), core)
        check(digest(group) == r["digest"] and re.fullmatch("[0-9a-f]{64}", r["sim"]), core)
        for key, row in group.items():
            ref = cases["d7mul"][key]
            check(all(row[k] == ref[k] for k in ("retired", "trace_sha256", "sha256", "expected")),
                  f"{key} changed program or retirement stream")
            if row["name"] == "fir":
                check(row["verified_outputs"] == 1024 and row["kernel_end"] -
                      row["kernel_start_exclusive"] == row["kernel_cycles"], "FIR bounds")


def estimate(key, build, name, scope, retired, cycles, m):
    record = dict(core=key, build=build, program=name, scope=scope, retired=retired,
                  cycles=cycles, ipc=f"{D(retired)/cycles:.9f}")
    for period in ("first_r2r", "first_all", "repeat_r2r", "repeat_all"):
        record[period + "_us"] = m[period + "_ps"] * cycles / 10**6
    return record


def render(base, read, csv_text):
    cases = load_cases(base, read)
    receipts = json.loads((base / "replay/product_checks.json").read_bytes())
    compare(cases, receipts)
    clocks = assemble(base, read)
    rows, totals = [], []
    for key, group in cases.items():
        for r in group.values():
            for prefix, scope in [("", "program"), ("kernel_", "kernel")]:
                if prefix and r["name"] != "fir":
                    continue
                rows.append(estimate(key, r["opt"], r["name"], scope, r[prefix + "retired"],
                                     r[prefix + "cycles"], clocks[key]))
    lines = [r"\newcommand{\RepeatWindowRows}{%"]
    for core, label in zip(FULL, DISPLAY, strict=True):
        m = clocks[core]
        line = [label, f"{m['repeat_r2r_ps']:,.2f}", f"{m['repeat_all_ps']:,.2f}"]
        for build in ("o1", "o3"):
            batch = [r for r in rows if r["build"] == build and r["core"] == core and
                     r["program"] != "fir" and r["scope"] == "program"]
            check(len(batch) == 21, core)
            count = sum(r["cycles"] for r in batch)
            retired = sum(r["retired"] for r in batch)
            value = estimate(core, build, "source21", "batch", retired, count, m)
            totals.append(value)
            line += [f"{value[p + '_us']/1000:,.3f}"
                     for p in ("first_r2r", "repeat_r2r", "repeat_all")]
        lines.append(" & ".join(line) + r"\\")
    lines.append("}")
    return {"product_programs.csv": csv_text(rows), "product_batches.csv": csv_text(totals),
            "window_rows.tex": "\n".join(lines) + "\n"}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--save", type=Path)
    args = cli.parse_args()

    def read(path):
        with path.open() as f:
            return list(csv.DictReader(f))

    source = load_cases(BASE, read)
    output = {key: recount(args.root, key, v) for key, v in source.items()}
    compare(source, output)
    if args.save:
        with args.save.open("x") as f:
            json.dump(output, f, indent=2)
            f.write("\n")
    else:
        check(json.loads((BASE / "replay/product_checks.json").read_bytes()) == output,
              "Changed measurements or simulator digest")
    print("Verified", sum(v["cases"] for v in output.values()), "programs")
