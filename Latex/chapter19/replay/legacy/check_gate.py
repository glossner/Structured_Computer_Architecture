"""Repeat the zero-delay cache tests with a previously built gate simulator."""
import argparse
import csv
from hashlib import sha256
from pathlib import Path
import subprocess


def check(path, expected):
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch for {path}")


def run(args):
    with Path(__file__).with_name("postmap.csv").open(newline="") as stream:
        rows = [r for r in csv.DictReader(stream) if r["stage"] == args.stage]
    if len(rows) != (3 if args.stage == "fixed" else 47):
        raise ValueError("Unexpected test count")
    args.output.mkdir(exist_ok=False)
    check(args.netlist, rows[0]["netlist_sha256"])
    for i, r in enumerate(rows):
        name = r["case"]
        if "/" in name:
            elf = args.cases / name / "dut/test.elf"
            signature = args.cases / name / "ref/Reference-Spike.signature"
        else:
            elf = args.diagnostics / name / "test.elf"
            signature = args.diagnostics / name / "spike.sig"
        check(elf, r["elf"])
        check(signature, r["expected"])
        log, sig = (args.output / f"{i}.{ext}" for ext in ("log", "sig"))
        limit = "1000000" if "/" in name else "2000"
        p = subprocess.run([args.sim.resolve(), "--elf", elf, "--signature", sig,
                            "--log", log, "--max-cycles", limit],
                           capture_output=True, text=True, timeout=120)
        if args.stage == "fixed":
            if p.returncode != 3 or "max cycles reached" not in p.stdout + p.stderr or sig.exists():
                raise ValueError(f"Did not reproduce the expected timeout for {name}")
        else:
            p.check_returncode()
            check(sig, r["expected"])
        check(log, r["log_sha256"])
        if len(log.read_text().splitlines()) != int(r["clocks"]):
            raise ValueError(f"Cycle count changed for {name}")
    print(args.stage, len(rows), "timeouts reproduced" if args.stage == "fixed" else "matches")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("original", "fixed", "fresh"))
    for field in ("netlist", "sim", "diagnostics", "cases", "output"):
        parser.add_argument(field, type=Path)
    run(parser.parse_args())
