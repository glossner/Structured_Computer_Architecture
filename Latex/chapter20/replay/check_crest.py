"""Compare both GU100 timer windows and the enclosing observer counts."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
CREST = HERE.parent / "crest"
READ = runpy.run_path(str(CREST / "collect.py"))
REPORT = runpy.run_path(str(CREST / "report.py"))
REVIEW = "7758a3c4e75cb6e66d2c84fa255861e4b6d05ccc"
REVISIONS = {"paired": "9bf31ad4eb6bc3d2032db4a9740f17674a7cf1c1",
             "crest4": REVIEW, "crest8": REVIEW}


def index(file):
    with file.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    data = {(r["core"], r["key"]): r for r in rows}
    if len(data) != len(rows):
        raise ValueError(f"Duplicate observation in {file}")
    return data


def fingerprint(direct, slots):
    body = json.dumps([direct, slots], sort_keys=True, separators=(",", ":"))
    return sha256(body.encode()).hexdigest()


def check(root=None, exact=False):
    clocks = index(CREST / "direct.csv")
    slots = index(CREST / "slots.csv")
    receipts = index(HERE / "crest_runs.csv")
    keys = {(cpu, key) for cpu in REVISIONS for key in REPORT["CASES"]}
    if set(clocks) != keys or set(receipts) != keys or set(slots) != {
            k for k in keys if k[0] != "paired"}:
        raise ValueError("Expected six runs and four slot budgets")
    for cpu, key in sorted(keys):
        ticket = receipts[cpu, key]
        for field in ("generated", "simulator", "timer", "counters"):
            if not re.fullmatch("[0-9a-f]{64}", ticket[field]):
                raise ValueError(f"Malformed {field} hash")
        for field in ("generated", "simulator"):
            if ticket[field] != receipts[cpu, "gzu"][field]:
                raise ValueError(f"Different {field} for the two inputs")
        direct, budget = clocks[cpu, key], slots.get((cpu, key))
        if root is not None:
            newer = READ["direct"](root / cpu / key, cpu, key)
            if newer != (direct, budget):
                raise ValueError(f"Changed fields for {cpu} {key}")
            if exact:
                for name, field in (("roi.txt", "timer"), ("rtl.log", "counters")):
                    if READ["digest"](root / cpu / key / name) != ticket[field]:
                        raise ValueError(f"Different {field} file for {cpu} {key}")
            direct, budget = newer
        REPORT["check_run"](direct, budget)
        if (ticket["revision"] != REVISIONS[cpu] or ticket["image"] != direct["image"]
                or ticket["observation"] != fingerprint(direct, budget)):
            raise ValueError(f"Unmatched source, image or observations for {cpu} {key}")
    return clocks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="parent of paired, crest4 and crest8")
    parser.add_argument("--exact", action="store_true", help="also require byte-identical output logs")
    args = parser.parse_args()
    for (name, case), row in check(args.root, args.exact).items():
        print(name, case, row["retired"], "checked,", row["timed"], "in", row["clocks"])
