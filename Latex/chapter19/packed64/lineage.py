"""Account for each missing operand in the bounded Harp64 prefix."""
from collections import Counter
import csv
from pathlib import Path
import re
import sys


def write(path, records):
    with path.open("w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=records[0], lineterminator="\n")
        out.writeheader()
        out.writerows(records)


def extract(assembly, meter, folder):
    owner = {}
    current = "other"
    for line in assembly.read_text().splitlines():
        symbol = re.match(r"[0-9A-Fa-f]+ <([^>]+)>:", line)
        if symbol and not symbol[1].startswith("."):
            current = symbol[1]
        match = re.match(r"([0-9a-f]+):\s+[0-9a-f]+\s+(\S+)", line)
        if match:
            owner[int(match[1], 16)] = current
    tally = Counter()
    with meter.with_suffix(".meter.csv").open() as src:
        for r in csv.DictReader(src):
            symbol = owner.get(int(r["root"]), "other")
            tally[symbol, int(r["near_full"]), int(r["pending"])] += int(r["slots"])
    counts = {k:int(v) for k,v in (s.split("=") for s in meter.read_text().splitlines())}
    if sum(tally.values()) != counts["issueOperands"]:
        raise ValueError("missing producer")
    write(folder/"prefix.csv", [counts])
    write(folder/"lineage.csv", [dict(symbol=k, near_full=f, pending=p, slots=n)
                                for (k,f,p),n in sorted(tally.items())])


if __name__ == "__main__":
    extract(*map(Path, sys.argv[1:]))
