"""Extract the physical-name sweep from simulator runs and matched mapped STA."""
import argparse
import csv
from hashlib import sha256
from pathlib import Path
import sys

from collect import check_timing
from collect_cadence import read, write
from replay_scalars import require

CORES = {"credit64": 64, "credit": 68, "names72": 72, "names76": 76}
PROGRAM = "nettle-aes"
# One code on every clock, in simulator enum order. Raw guard bits are separate.
BLOCKS = "full refill raw waw port control loadUse redirects wait stop".split()


def reservations(folder, core, reference):
    """Replay the free-list count only on this straight-line, fault-free trace."""
    available = CORES[core] - 32
    stalls = clocks = 0
    require(sha256((folder / "retired.bin").read_bytes()).hexdigest() == reference["trace_sha256"],
            f"Independent stream differs for {core}")
    with (folder / "cycles.txt").open() as g, (folder / "execution.txt").open() as h:
        pairs = zip(csv.DictReader(g, delimiter=" "), csv.DictReader(h, delimiter=" "), strict=True)
        for clocks, (v, t) in enumerate(pairs, 1):
            require(v["cycle"] == t["cycle"] == str(clocks) and v["rows"] == t["rows"] and
                    t["redirect"] == v["redirect"] == "0", f"Stream alignment {core} {clocks}")
            if int(v["prf"]):
                require(int(v["rows"]) < 8 and v["rob"] == "0" and available == 0,
                        f"Unexpected collision at {core} {clocks}")
                stalls += 1
            if clocks <= 21:
                yield dict(core=core, cycle=clocks, free=available, allocated=t["allocated"],
                           freed=t["freed"], **{k: v[k] for k in ("rows", "prf", "rob", "grants", "commits")})
            available += int(t["freed"]) - int(t["allocated"])
            require(0 <= available <= CORES[core] - 32, f"Name count {core} {clocks}")
    require(clocks == int(reference["cycles"]) and stalls == int(reference["prf"]) and
            available == CORES[core] - 32, f"Conservation at stop for {core}")


def observe(folder, core, reference):
    """Count simultaneous guards directly. Do not infer their overlap from the block code."""
    require(sha256((folder / "program.bin").read_bytes()).hexdigest() == reference["trace"],
            f"Observation replay changed {core}")
    both = space = full = rob = commits = clocks = 0
    codes = [0] * len(BLOCKS)
    with (folder / "program.txt").open("rb") as f:
        fields = next(f).split()
        require(fields == b"cycle grants commits block memory rows pending rob prf bank redirect".split(),
                "Different cadence format")
        for clocks, line in enumerate(f, 1):
            cycle, _, n, block, _, rows, _, r, p, _, _ = line.split()
            require(int(cycle) == clocks and rows in b"012345678" and len(rows) == 1 and
                    r in (b"0", b"1") and p in (b"0", b"1") and (r == b"0" or rows == b"8"),
                    f"Cadence mismatch for {core}")
            code = int(block)
            require(0 <= code < len(BLOCKS), "Unknown block code")
            codes[code] += 1
            if BLOCKS[code] == "waw":
                require(p == b"1" and r == b"0", "Name priority without an independent request")
            if BLOCKS[code] == "control":
                require(r == b"1", "ROB priority without a dispatch block")
            commits += int(n)
            rob += r == b"1"
            if p == b"1":
                both += r == b"1"
                space += rows != b"8"
                full += rows == b"8" and r == b"0"
    require(codes == [int(reference[k]) for k in BLOCKS], f"Priority counts differ for {core}")
    require((clocks, commits, rob, both + space + full) ==
            tuple(int(reference[k]) for k in ("cycles", "retired", "robFull", "prfFull")),
            f"Run counters differ from observation for {core}")
    return dict(core=core, build="o1", name=PROGRAM, prf_with_row_space=space,
                prf_full_no_request=full, prf_and_rob=both)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("work", "code", "mapped", "budgets", "liberty", "lef", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    sys.path.insert(0, str(args.code / "physical_design/asap7"))
    import report
    area = report.areas(args.liberty, args.lef)
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    timing, stages, suite, cadence, trace, guards = [], [], [], [], [], []
    for core in CORES:
        mapped, budget = args.mapped / core, args.budgets / core
        rtl, net = check_timing(mapped)
        result = report.row(mapped, area, {})
        keys = ("cells flops um2 r2r r2r_from r2r_to overall overall_from overall_to "
                "inputs outputs through electrical hold").split()
        timing.append(dict(core=core, rtl_sha256=rtl, netlist_sha256=net,
                           **{k: result[k] for k in keys}))
        require((budget / "r2r.rpt").read_bytes() == (mapped / "r2r.rpt").read_bytes(),
                f"Inconsistent budget for {core}")
        stages.extend(dict(core=core, **r) for r in read(budget / "budget.csv"))
        folder = args.work / core
        alias = "retimed" if core == "credit64" else core
        focused = [dict(r, core=core) for r in read(folder / "cadence.csv") if r["core"] == alias]
        cadence.extend(focused)
        long_run, = [r for r in focused if r["kind"] == "independent" and r["count"] == "32768"]
        trace.extend(reservations(folder, core, long_run))
        for r in read(folder / "runs.csv"):
            fields = ("result image_sha256 retired cycles issued robFull prfFull "
                      "group0 group1 group2 group3 group4").split() + BLOCKS
            suite.append(dict(core=core, build=r["build"], name=r["program"], trace=r["trace_sha256"],
                              **{k: r[k] for k in fields}))
        sample, = [r for r in suite if r["core"] == core and r["build"] == "o1" and r["name"] == PROGRAM]
        guards.append(observe(folder, core, sample))
    for name, rows in (("timing", timing), ("stages", stages), ("suite", suite),
                       ("cadence", cadence), ("trace", trace), ("guards", guards)):
        write(out / (name + ".csv"), rows)
        print(name, len(rows))


if __name__ == "__main__":
    main()
