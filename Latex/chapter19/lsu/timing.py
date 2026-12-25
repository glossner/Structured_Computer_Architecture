"""Extract the exact path endpoints and constraints used by KryptoNyte."""
import argparse
import csv
import hashlib
import re
from decimal import Decimal
from pathlib import Path
import sys

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("repo", type=Path)
p.add_argument("library", type=Path)
p.add_argument("mapped", type=Path)
p.add_argument("output", type=Path)
p.add_argument("--cores", nargs="+", default=("rapid","swift","rapidb","swiftb","swiftc","paced","pacedb","rapids","swifts","paceds"))
args = p.parse_args()
sys.path.insert(0, str(args.repo / "physical_design/asap7"))
import report

def budget(directory):
    # Use the cell and capture terms as reported. Rounding the displayed
    # STA fields to four places can cost a few ten-thousandths of a ps.
    path = (directory / "r2r.rpt").read_text()
    arrival = Decimal(re.search(r"^\s*([\d.]+) +data arrival time", path, re.M)[1])
    setup = -Decimal(re.search(r"^\s*([\d.-]+) +[\d.]+ +library setup time", path, re.M)[1])
    cells = [s.split() for s in path.splitlines() if re.match(
        r"^\s*\d+\s+[\d.]+\s+[\d.]+\s+[\d.-]+\s+[\d.]+\s+[v^]", s)]
    if not cells or not cells[0][6].endswith(("/Q","/QN")):
        raise ValueError(f"Missing launch flop in {directory}")
    cq = Decimal(cells[0][3])
    return dict(clk_q=cq, logic=arrival-cq, setup=setup,
                peak_fanout=max(int(c[0]) for c in cells))


areas = report.areas(args.library, None)
rows = []
for name in args.cores:
    directory = args.mapped / name
    item = report.row(directory, areas, {})
    for filename, field in (("rtl.sha256","rtl_manifest_sha256"), ("netlist.v","netlist_sha256")):
        with (directory / filename).open("rb") as f:
            item[field] = hashlib.file_digest(f, "sha256").hexdigest()
    item.update(budget(directory))
    rows.append(item)
with args.output.open("w") as f:
    w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
