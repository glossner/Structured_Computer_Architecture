"""Extract the three speculative-block trials and the instrumented Tag pilot."""
import argparse
from pathlib import Path
import re
import sys

from collect import check_timing
from collect_cadence import read, write
from replay_scalars import require

CORES = ("tandem", "scout", "coupled")
PILOT = ("coremark", "dhrystone", "rv32i_bench")
EARLY = "peekable storeClear offers previews rereads lead".split()
FIELDS = ("cycles retired result loads stores issued redirects robFull prfFull "
          "contention memConflict recoveryBubbles branchMiss jalrMiss earlyUsed earlyWrong "
          "multi multiTaken peakControls peakTaken retry follow fetch words active noReady "
          "constrained pushed dispatched").split()
FIELDS += [f"{k}{i}" for k in ("group", "grant", "controlIssue") for i in range(5)]


def counters(core, build, name, r):
    return dict(core=core, build=build, name=name, **{k: r[k] for k in FIELDS},
                **{k: r[k] if core in ("scout", "coupled") else "" for k in EARLY})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("work", "code", "liberty", "lef", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    sys.path.insert(0, str(args.code / "physical_design/asap7"))
    import report
    area = report.areas(args.liberty, args.lef)
    out, w = args.out, args.work
    out.mkdir(exist_ok=True, parents=True)
    tables = {k: [] for k in ("timing", "stages", "cadence", "fir", "pilot", "suite")}
    for name in ("tagwatch", *CORES):
        core = "tag" if name == "tagwatch" else name
        folder = w / name
        for program in PILOT:
            log = folder / "pilot" / ("o1-" + program + ".log")
            r = dict(re.findall(r"(\w+)=(-?\d+)", log.read_text()))
            tables["pilot"].append(counters(core, "o1", program, r))
        tables["fir"].extend(read(folder / "fir.csv"))
        if name == "tagwatch":
            continue
        mapped, budget = w / "mapped" / core, w / "budgets" / core
        rtl, net = check_timing(mapped)
        result = report.row(mapped, area, {})
        keys = ("cells flops um2 r2r r2r_from r2r_to overall overall_from overall_to "
                "inputs outputs through electrical hold").split()
        tables["timing"].append(dict(core=core, rtl_sha256=rtl, netlist_sha256=net,
                                     **{k: result[k] for k in keys}))
        require((budget / "r2r.rpt").read_bytes() == (mapped / "r2r.rpt").read_bytes(),
                f"Inconsistent budget for {core}")
        tables["stages"].extend(dict(core=core, **r) for r in read(budget / "budget.csv"))
        tables["cadence"].extend(read(folder / "focused/cadence.csv"))
        for r in read(folder / "suite/runs.csv"):
            s = counters(core, r["build"], r["program"], r)
            tables["suite"].append(dict(**s, image_sha256=r["image_sha256"], trace=r["trace_sha256"]))
    tables["sizing"] = read(w / "sizing.csv")
    for name, rows in tables.items():
        write(out / (name + ".csv"), rows)
        print(name, len(rows))


if __name__ == "__main__":
    main()
