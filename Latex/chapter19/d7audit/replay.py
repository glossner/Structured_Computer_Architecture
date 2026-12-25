"""Check a D7 timing replay against the archived image, event counts and sensitivity matrix."""
import argparse
import csv
from hashlib import file_digest
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent


def rows(table):
    with (ROOT / (table + ".csv")).open() as f:
        return list(csv.DictReader(f))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def replay(work, select, modes):
    samples = {(r["build"], r["program"]): r for r in rows("traces") if r["images"] == "1"}
    cases = {(r["build"], r["program"], r["mode"]): r for r in rows("model") if r["images"] == "1"}
    settings = list(dict.fromkeys(k[2] for k in cases))
    check(len(cases) == 43 * 38 and len(settings) == 38, "matrix")
    if select:
        samples = {k: r for k, r in samples.items() if k[1] in select}
        check({k[1] for k in samples} == set(select), "unknown workload")
    check(all(k in settings for k in modes), "unknown setting")
    for (build, name), record in samples.items():
        folder = work / build / name
        image, trace = folder / "code.bin", folder / "retire.raw"
        for file, field in [(image, "image_sha256"), (trace, "trace_sha256")]:
            with file.open("rb") as f:
                check(file_digest(f, "sha256").hexdigest() == record[field], file)
        variants = modes or settings
        command = [work / "d7", image, trace, *variants]
        lines = subprocess.check_output(command, text=True).splitlines()
        check(len(lines) == len(variants), name)
        for expected, line in zip(variants, lines):
            mode, *pairs = line.split()
            check(mode == expected, mode)
            metrics = dict(item.split("=") for item in pairs)
            row = cases[build, name, mode]
            for key in ("cycles", "retired", "redirects"):
                check(row[key] == metrics[key], (name, mode, key))
            if mode == "stock":
                for key, value in metrics.items():
                    check(record[key] == value, (build, name, mode, key, record[key], value))
        print("PASS", build, name, len(variants), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--select", nargs="+", default=[])
    p.add_argument("--modes", nargs="+", default=[])
    args = p.parse_args()
    replay(args.work.resolve(), args.select, args.modes)
