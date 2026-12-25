"""Run or verify a single official GU performance or validation image."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
CONTROL = HERE.parent / "coremark"
FIELDS = ["ramEligible", "ramOlder", "ramDisjoint", "ramCover", "ramHit", "ramCommitted"]


def load(path):
    return json.loads(path.read_text())


def counts(path):
    return {key: int(value) for key, value in re.findall(r"(\w+)=(\d+)", path.read_text())}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def stream_checked(command, env, compare, retired, expected):
    """Feed the same binary comparator and hash every unmodified RTL byte."""
    h = hashlib.sha256()
    size = 0
    with subprocess.Popen(command, env=env, stdout=subprocess.PIPE) as rtl, \
            subprocess.Popen([*compare, "/dev/stdin"], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE) as checker:
        with rtl.stdout, checker.stdin:
            while data := rtl.stdout.read(256 * 1024):
                h.update(data)
                size += len(data)
                checker.stdin.write(data)
        report = checker.stdout.read().decode()
        if checker.wait() or rtl.wait():
            raise RuntimeError("simulation or Spike comparison failed")
    if size != 28 * retired or h.hexdigest() != expected:
        raise ValueError("incorrect stream length or SHA-256")
    return report


def verify(args):
    folder = args.work / args.case
    destination = args.output / args.cpu / args.case
    destination.mkdir(exist_ok=True, parents=True)
    with (CONTROL / "observed.csv").open() as f:
        baseline, = [r for r in csv.DictReader(f) if r["key"] == args.case]
    with (CONTROL / "references.csv").open() as f:
        golden, = [r for r in csv.DictReader(f) if r["key"] == args.case]
    build = load(folder / "build.json")
    ref = load(folder / "ref.json")
    assert ref["Iterations"] == 100 and ref["size"] == 666
    for field in ("begin", "end", "retired", "crclist", "crcmatrix", "crcstate",
                  "crcfinal", "seedcrc"):
        assert int(golden[field]) == ref[field], field
    assert build["image"] == golden["image"] == baseline["image"] == digest(folder / "code.bin")
    trace = destination / "rtl.raw"
    compare = [args.work / "reference", "compare", folder / "spike.raw"]
    if args.stream and not args.sim:
        raise ValueError("--stream requires --sim")
    if args.sim:
        env = dict(os.environ, D7_CALL_COUNTS="1", TIMER_BEGIN=str(build["start_time"]),
                   TIMER_END=str(build["stop_time"]), METER=str(destination / "meter"))
        env.pop("D7_ORDERED_ONLY", None)
        command = [args.sim.resolve(), "--bin", folder / "code.bin", "--tohost", "2147745792",
                   "--max-cycles", "310000000", "--log", destination / "rtl.log"]
        if args.stream:
            checked = stream_checked(command, env, compare, ref["retired"], baseline["trace"])
        else:
            with trace.open("wb") as output:
                subprocess.run(command, stdout=output, env=env, check=True)
    if not args.stream:
        assert trace.stat().st_size == 28 * ref["retired"] and digest(trace) == baseline["trace"]
        checked = subprocess.check_output([*compare, trace], text=True)
    m = counts(destination / "meter")
    log = counts(destination / "rtl.log")
    assert log["result"] == 1 and log["retired"] == ref["retired"]
    assert checked.strip() == f"matched={ref['retired']}"
    assert (m["begin"], m["end"]) == (ref["begin"], ref["end"])
    n, cycles = m["end"]-m["begin"], m["last"]-m["first"]+1
    assert cycles <= log["cycles"] and n == int(baseline["retired"])
    for key in ["loads", "stores", "controls", "products", "conditional"]:
        assert m[key] == int(baseline[key])
    for field, count in [("retire", n), ("issue", m["grants"])]:
        hist = [m[field + str(i)] for i in range(5)]
        assert sum(hist) == cycles and sum(i*h for i, h in enumerate(hist)) == count
    assert m["retire0"] == sum(m["idle" + str(i)] for i in range(6))
    assert m["issue0"] == m["noPending"] + m["none"]
    # A completed private load can be in the middle of a retirement packet.
    # Only ordinary demand operations count at the binding port.
    assert m["stores"] <= m["memEnd"] <= m["loads"] + m["stores"]
    assert 0 < log["ramCommitted"] <= min(log["loads"], log["ramHit"])
    row = dict(core=args.cpu, image=baseline["image"], trace=baseline["trace"], key=args.case,
               total=log["cycles"], cycles=cycles, retired=n, **m, **{k:log[k] for k in FIELDS})
    (destination / "verified.json").write_text(json.dumps(row, indent=2) + "\n")
    print(args.cpu, args.case, n, cycles, n/cycles)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="CoreMark reference directory")
    parser.add_argument("output", type=Path)
    parser.add_argument("cpu", help="folder name of this measurement")
    parser.add_argument("case", choices=["gzu", "gzu-validation"])
    parser.add_argument("--sim", type=Path, help="observer binary, omit to verify saved artifacts")
    parser.add_argument("--stream", action="store_true",
                        help="check records as produced without saving another raw file (Linux)")
    verify(parser.parse_args())
