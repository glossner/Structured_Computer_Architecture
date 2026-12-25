"""Replay the archived D7 ADDI probe with an independent Spike check."""
import argparse
import csv
from hashlib import sha256
from pathlib import Path
import subprocess
import sys


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('sim', type=Path, help="KryptoNyte tests/sim")
    p.add_argument('out', type=Path)
    p.add_argument('models', type=Path, nargs='+', help="named Verilator binaries")
    args = p.parse_args()
    tools = args.sim.resolve() / "issue_study"
    sys.path[:0] = [str(tools / "d7mul"), str(tools), str(tools.parent.parent / "riscof")]
    from build import reference
    from retirement_sanity import TOHOST, execution_summary, program, run_case
    from issue_trace import verify
    src = Path(__file__).resolve().parents[1] / "retirement/controls.csv"
    with src.open() as f:
        controls = [r for r in csv.DictReader(f) if r['core'] == 'sustained']
    assert len(controls) == 3
    rows = []
    for r in controls:
        kind, n = r["kind"], int(r["count"])
        d = args.out / str(n)
        d.mkdir(parents=True, exist_ok=True)
        img = d / "code.bin"
        img.write_bytes(program(kind, n)[0])
        assert reference(d, "z", TOHOST, 1) == n + 3
        with (d / "check.txt").open("w") as out:
            subprocess.run(["spike", "--isa=rv32i_zmmul_zicclsm", "-m0x80000000:0x400000",
                            "--log-commits", "--log=" + str(d/"reference.log"), "-d",
                            "--debug-cmd=" + str(d/"spike.cmd"), d/"spike.elf"],
                           check=True, stdout=out, stderr=out, timeout=90)
        for model in args.models:
            core = model.name.removesuffix("_sim")
            stats, image, digest, execution = run_case(model, core, kind, n, d, 200000)
            assert image == r['image_sha256'] and digest == r['trace_sha256']
            longest = execution_summary(execution, stats)
            trace = d / (core + ".trace")
            stream = subprocess.check_output([model, "--bin", img, "--tohost", str(TOHOST),
                                              "--trace", trace, "--log", d/(core+".log")])
            assert sha256(stream).hexdigest() == digest
            assert verify(trace, d/"reference.log", TOHOST) == n + 3
            row = dict(core=core, kind=kind, count=n, longest4=longest,
                       image_sha256=image, trace_sha256=digest)
            row.update({k: stats[k] for k in r if k not in row})
            print(core, n, longest, row["cycles"], row["prfFull"])
            rows.append(row)
    with (args.out/"integer.csv").open("w") as f:
        w = csv.DictWriter(f, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run with assertions enabled")
    main()
