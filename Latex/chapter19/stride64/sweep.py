"""Verify any one scheduling receipt or the complete measured grid."""
import argparse
import csv
import hashlib
from pathlib import Path
import subprocess


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model",type=Path)
    p.add_argument("trace",type=Path)
    p.add_argument("--all",action="store_true",help="repeat every row (slow)")
    args=p.parse_args()
    root = Path(__file__).resolve().parent
    with (root.parent/"carry64/observed.csv").open() as f:
        control, = [r for r in csv.DictReader(f) if r["key"]=="gzu"]
    with args.trace.open("rb") as f:
        sha = hashlib.file_digest(f,"sha256").hexdigest()
    if sha != control["trace"]:
        raise ValueError("supply the checked GU performance rtl.raw")
    with (root/"bounds.csv").open() as f:
        runs = list(csv.DictReader(f))
    checked = 0
    for r in runs:
        row = r["capacity_unit"] == "packet_rows"
        if not args.all and not (row and r["capacity"] == "16" and
                                 r["issue"] == "banked" and r["load_gap"] == "2"):
            continue
        text = subprocess.check_output([args.model.resolve(),args.trace,control["begin"],control["end"],
                                        r["capacity"],r["load_gap"],r["supply"],r["issue"],
                                        "fullrow" if row else "initial"],text=True)
        got = dict(s.split("=") for s in text.strip().split(","))
        if (got["retired"],got["cycles"]) != (r["retired"],r["cycles"]):
            raise ValueError((r,got))
        checked += 1
    if checked != (56 if args.all else 1):
        raise ValueError("missing replay")
    print(f"verified {checked} schedules")


if __name__=="__main__":
    main()
