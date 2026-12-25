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
    out = subprocess.check_output([args.bounds.resolve(), trace, "0", image["retired"]], text=True)
    row, = csv.DictReader(io.StringIO(out))
    rows.append(dict(opt=opt, name=name, trace=image["trace_sha256"], **row))
with args.output.open("w") as f:
    w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
