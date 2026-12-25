"""Join the LSU replay directories. No timing or instruction results are imputed."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

HISTORY = ("rapid", "swift", "paced")
TRIAL = tuple(c + "b" for c in HISTORY)
CURRENT = tuple(c + "s" for c in HISTORY)
COLUMNS = """core opt name image trace result retired cycles loads stores issued redirects
             robFull prfFull contention memConflict forwarded group0 group1 group2 group3 group4
             ramEligible ramOlder ramDisjoint ramCover ramHit ramCommitted""".split()


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def save(path, rows):
    with path.open("w") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def collect(args):
    src, dst = args.runs, args.output
    dst.mkdir(parents=True, exist_ok=True)
    save(dst / "fir.csv", read(src / "firB/fir.csv") + read(src / "firS/fir.csv"))
    measured = []
    for core in HISTORY + TRIAL + CURRENT:
        for key in ("gzu",) if core in HISTORY else ("gzu", "gzu-validation"):
            folder = src / "cm" / core / key
            row = json.loads((folder / "verified.json").read_text())
            if row["core"] != core or row["key"] != key:
                raise ValueError(f"Incorrect observer label in {folder}")
            measured.append(row)
    save(dst / "observed.csv", measured)

    rows = []
    for path in args.suite:
        for row in read(path):
            rows.append({k:row[k] for k in COLUMNS})
    save(dst / "hardware.csv", sorted(rows, key=lambda r:(r["opt"],r["name"],r["core"])))

    micros = read(src / "final-micro/micro.csv")
    for row in micros:
        if row["core"] != "mulflow":
            row["core"] += "b"
    for core in CURRENT:
        for row in read(src / "sealed" / core / "micro/micro.csv"):
            if row["core"] != core[:-1]:
                raise ValueError(f"Incorrect microbenchmark label in {core}")
            row["core"] = core
            micros.append(row)
    save(dst / "micro.csv", micros)

    rows = []
    image = digest(args.images / "o1/coremark/z/code.bin")
    for core in ("mulflow",) + HISTORY + TRIAL + ("swiftc",) + CURRENT:
        folder = src / "quick" / core
        suffix = ""
        if core in ("rapid","swift"):
            folder = src / "first/quick" / core
        elif core in ("rapidb","swiftb"):
            folder = src / "quick" / core[:-1]
        elif core in CURRENT:
            folder, suffix = src / "sealed" / core, "-active"
        entries = dict(re.findall(r"(\w+)=(\d+)", (folder / ("log"+suffix)).read_text()))
        rows.append(dict(core=core, image=image, trace=digest(folder / ("trace"+suffix)),
                         **{k:entries[k] for k in ("result","retired","cycles")}))
    save(dst / "short.csv", rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs", type=Path)
    p.add_argument("images", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("suite", type=Path, nargs="+")
    collect(p.parse_args())
