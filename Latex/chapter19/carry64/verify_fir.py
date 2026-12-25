"""Run the two exact compiled C references once, then check every RTL retirement."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

from collect import CORES, HERE


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sim", type=Path, help="KryptoNyte tests/sim directory")
    p.add_argument("images", type=Path)
    p.add_argument("root", type=Path, help="scratch directory containing run/<core>/fir")
    args = p.parse_args()
    sim = args.sim.resolve()
    sys.path[:0] = [str(sim/"issue_study/d7mul"), str(sim.parent/"riscof")]
    from build import reference, require, sha
    from issue_trace import verify
    with (HERE.parent/"products/flow/flow.csv").open() as f:
        cases = {r["opt"]:r for r in csv.DictReader(f) if r["name"] == "fir"}
    require(cases.keys() == {"o1","o3"}, "missing builds")
    for opt, r in sorted(cases.items()):
        d = args.root.resolve() / "fir-reference" / opt
        d.mkdir(exist_ok=True, parents=True)
        image = d/"code.bin"
        if not image.exists():
            image.symlink_to(args.images.resolve()/opt/"fir/z/code.bin")
        require(sha(image) == r["sha256"], image)
        count = reference(d, "z", int(r["tohost"]), int(r["expected"]))
        require(count == int(r["retired"]), "length")
        log = d/"spike.txt"
        with (d/"verify.log").open("w") as f:
            subprocess.run(["spike","--isa=rv32i_zmmul_zicclsm","-m0x80000000:0x400000",
                            "--log-commits","--log="+str(log),"-d","--debug-cmd="+str(d/"spike.cmd"),
                            d/"spike.elf"], stdout=f, stderr=f, check=True, timeout=90)
        for core in CORES:
            run = args.root/"run"/core/"fir"/core/opt
            require(sha(run/"rtl.raw") == r["trace_sha256"], run)
            require(verify(run/"retirements", log, int(r["tohost"])) == count, run)
        print(f"{opt} matched all {count} retirements on {len(CORES)} configurations")


if __name__ == "__main__":
    main()
