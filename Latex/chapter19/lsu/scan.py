"""Apply the same dependency relaxation to the 45 recorded Flow32 streams."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("bounds", type=Path)
p.add_argument("images", type=Path)
p.add_argument("output", type=Path)
p.add_argument("--bypass", action="store_true", help="one-clock integer wakeup and load sensitivity")
args = p.parse_args()
with (Path(__file__).resolve().parents[1] / "products/flow/flow.csv").open() as f:
    images = list(csv.DictReader(f))
rows = []
for image in images:
    opt, name = image["opt"], image["name"]
    trace = args.images / opt / name / "z/rtl.raw"
    with trace.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != image["trace_sha256"]:
            raise ValueError(f"retirement trace mismatch on {name} {opt}")
    cmd = [args.bounds.resolve(), trace, "0", image["retired"]]
    if args.bypass:
        cmd.append("--bypass")
    out = subprocess.check_output(cmd, text=True)
    records = list(csv.DictReader(io.StringIO(out)))
    if args.bypass:
        if [r["load"] for r in records] != list("12345") or not all(
                (r["retired"], r["alu"], r["product"]) == (image["retired"], "1", "5")
                for r in records):
            raise ValueError(f"wrong sensitivity sweep for {name} {opt}")
        row = dict(retired=image["retired"], **{"load"+r["load"]:r["clocks"] for r in records})
    else:
        row, = records
    rows.append(dict(opt=opt, name=name, trace=image["trace_sha256"], **row))
with args.output.open("w") as f:
    w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
