"""Compare each original observer column, binary and full retirement stream with a fresh GU run."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def check(directory, table):
    with table.open() as src:
        rows = [r for r in csv.DictReader(src) if r["key"] in ("gzu", "gzu-validation")]
    if sorted(r["key"] for r in rows) != ["gzu", "gzu-validation"]:
        raise ValueError(f"Missing timer or duplicate input in {table}")
    for r in rows:
        run = directory / r["key"]
        observed = json.loads((run / "checked.json").read_text())
        if len(r) != 53 or set(observed) != set(r):
            raise ValueError(f"Expected all 53 fields in {run}")
        different = [field for field in r if str(observed[field]) != r[field]]
        if different:
            raise ValueError(f"{run} differs in " + ", ".join(different))
        if digest(run / "code.bin") != r["image"] or digest(run / "rtl.raw") != r["trace"]:
            raise ValueError(f"Different input or retirement stream in {run}")
        print(r["core"], r["key"], "53 fields, image and retirement stream match")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("flow", type=Path)
    p.add_argument("tag", type=Path)
    args = p.parse_args()
    check(args.flow, HERE / "coremark/observed.csv")
    check(args.tag, HERE / "scalar_zmmul/hundred.csv")
