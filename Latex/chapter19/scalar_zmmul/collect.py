"""Collect validated scalar product replays and the matched pre-layout STA reports."""
import argparse
import csv
import hashlib
import json
import os
import re
from pathlib import Path
import sys

NAMES = """issue1 issuestaged issuecycle issue2 issue3 issue4 reorder specu
unified early combined balanced pair32 quad32 quad64 deep retimed tag scout
simul1 simul2 simul4 solo1 solo2 solo4""".split()
EXTRA = "issue1 issuecycle issue4 tag".split()


def read(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def save(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_short(folder, r, stats):
    tag = "tag" if r["isa"] == "rv32i" else "mulflow"
    d = folder / r["core"] / (tag + "-" + r["build"])
    n = int(r["harts"])
    if r["core"].startswith(("simul", "solo")):
        harts = stats(d, 0, n)
    else:
        raw = d / "rtl.raw"
        harts = [dict(re.findall(r"(\w+)=(\d+)", (d / "rtl.log").read_text()), trace=sha(raw))]
        if raw.stat().st_size != 28*int(r["retired"]):
            raise ValueError(f"wrong retirement stream size for {d}")
    if (len(harts) != n or any(h["result"] != "1" or h["trace"] != r["trace"] or
                                int(h["retired"])*n != int(r["retired"]) for h in harts)
            or [int(h["cycles"]) for h in harts] != list(map(int, r["hart_cycles"].split()))):
        raise ValueError(f"short replay mismatch in {d}")


def check_legacy(folder):
    records = read(folder / "legacy.csv")
    for r in records:
        d = folder / (r["program"] + "-" + r["isa"])
        stem = r["core"] + "." + r["thread"]
        cycles = re.findall(r"^cycle=0x([0-9a-fA-F]+)", (d / (stem+".log")).read_text(), re.M)
        if (r["image"] != sha(d / "test.elf")
                or r["signature"] != sha(d / "spike.sig")
                or r["signature"] != sha(d / (stem+".sig"))
                or [int(w, 16) for w in cycles] != list(range(int(r["cycles"])))):
            raise ValueError(f"legacy replay mismatch in {d} for {stem}")
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="KryptoNyte checkout")
    parser.add_argument("work", type=Path, help="scratch directory laid out as in README")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    sys.path.insert(0, str(args.repo / "physical_design/asap7"))
    sys.path.insert(0, str(args.repo / "tests/sim"))
    from smt_records import stats
    import report

    areas = report.areas(Path(os.environ["ASAP7_LIB"]), None)
    clocks, runs = [], []
    legacy = []
    for name in NAMES + ["zero", "cache", "tetra", "octo"]:
        old = name not in NAMES
        folder = args.work / "mapped" / (name + ("legacyz" if old else "z"))
        r = report.row(folder, areas, {})
        net = sha(folder / "netlist.v")
        if net != (folder / "netlist.sha256").read_text().split()[0]:
            raise ValueError(f"mapped netlist digest mismatch for {name}")
        output = legacy if old else clocks
        output.append(dict(core=name, rtl_manifest=sha(folder / "rtl.sha256"), netlist=net,
                           **{k: r[k] for k in ("cells", "flops", "um2", "r2r", "r2r_from", "r2r_to",
                              "overall", "overall_from", "overall_to", "electrical", "hold")}))
        if old:
            continue
        for build in (["o1", "o3"] if name in EXTRA else ["o1"]):
            f = Path(name) / (build + ".csv")
            base, = read(args.work / "controls" / f)
            soft, hard = read(args.work / "results" / f)
            if soft != base or soft["core"] != name or hard["core"] != name:
                raise ValueError(f"{f} product hardware changed an RV32I record or elapsed cycles")
            for variant, row in (("base", base), ("soft", soft), ("hard", hard)):
                check_short(args.work / ("controls" if variant == "base" else "results"), row, stats)
                runs.append(dict(variant=variant, **row))
    save(args.output / "legacy_mapped.csv", legacy)
    save(args.output / "legacy.csv", check_legacy(args.work / "legacy"))
    save(args.output / "mapped.csv", clocks)
    save(args.output / "short.csv", runs)
    # These are the same fields as the original 100-iteration run.
    long = []
    for key in ("gzu", "gzu-validation"):
        d = args.work / "cm100" / key
        row = json.loads((d / "checked.json").read_text())
        if row["trace"] != sha(d / "rtl.raw") or row["image"] != sha(d / "code.bin"):
            raise ValueError(f"changed {key} artifact")
        long.append(row)
    save(args.output / "hundred.csv", long)


if __name__ == "__main__":
    main()
