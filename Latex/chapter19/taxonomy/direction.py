"""Replay D7 with a cold direction predictor. Preserve the indirect policy."""
import argparse
import csv
import hashlib
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODES = ("stock", "backward", "bim256", "bim1024", "xor64", "xor256", "xor1024", "perfectB")
JOINT = ("BS", "CBS", "CBSU", "PCBSU", "FCBSU")


def read(name):
    with (HERE.parent / name).open() as f:
        return list(csv.DictReader(f))


def require(cond, label):
    if not cond:
        raise ValueError(label)


def run(folder, r, modes):
    build, name = r["build"], r["program"]
    data = folder / build / name
    code, trace = data / "code.bin", data / "retire.raw"
    for path, key in ((code, "image_sha256"), (trace, "trace_sha256")):
        with path.open("rb") as f:
            require(hashlib.file_digest(f, "sha256").hexdigest() == r[key], path)
    lines = subprocess.check_output([folder / "d7", code, trace, *modes], text=True)
    records = []
    for mode, line in zip(modes, lines.splitlines(), strict=True):
        label, *tokens = line.split()
        require(label == mode, (build, name, mode))
        obs = dict(tok.split("=") for tok in tokens)
        if mode == "stock":
            for key, value in obs.items():
                require(r[key] == value, (build, name, key, value, r[key]))
        oracle = mode in ("PCBSU", "FCBSU")
        expect_jalr = "0" if oracle else r["misses1"]
        require(r["retired"] == obs["retired"] and obs["misses1"] == expect_jalr
                and obs["misses2"] == "0", (name, mode, "control class"))
        misses = int(obs["misses0"])
        require(misses + int(obs["misses1"]) == int(obs["redirects"]), name)
        require((not oracle and mode != "perfectB") or misses == 0, name)
        records.append(dict(build=build, program=name, mode=mode, retired=r["retired"],
                            cycles=obs["cycles"], bxx_misses=misses, jalr_misses=obs["misses1"],
                            redirects=obs["redirects"], grants=obs["issued"]))
    print("PASS", build, name, flush=True)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="Existing d7audit/replay.py input tree")
    parser.add_argument("out", type=Path)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--joint", action="store_true", help="Test interacting 32-entry schedules")
    opts = parser.parse_args()
    modes = JOINT if opts.joint else MODES
    records = [r for r in read("d7audit/traces.csv") if r["images"] == "1"]
    require(len(records) == len({(r["build"],r["program"]) for r in records}) == 43, "inputs")
    records.sort(key=lambda r: -int(r["cycles"]))
    with ThreadPoolExecutor(max_workers=opts.jobs) as pool:
        results = [x for group in pool.map(lambda r: run(opts.work.resolve(), r, modes), records) for x in group]
    results.sort(key=lambda r: (r["build"], r["program"], modes.index(r["mode"])))
    with opts.out.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    main()
