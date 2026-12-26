"""Observe retirement edges after stores, and arithmetic finish delays."""
from collections import Counter
import csv
from pathlib import Path
import sys


def pcs(field):
    return [int(x,16) for x in field.split(",") if x and x != "-"]


def measure(core, d):
    gaps = {}
    for name in ("mul","fir-taps"):
        with (d/"products"/name/"grant.txt").open() as f:
            rows = list(csv.DictReader(f,delimiter=" "))
        start, n = (0x80000010,4096) if name == "mul" else (0x80000040,7168)
        def times(field):
            values = [(pc,int(r["cycle"])) for r in rows
                      for pc in pcs(r[field]) if start<=pc<start+4*n]
            if len(values)!=n or len(dict(values))!=n:
                raise ValueError("duplicate or missing arithmetic event")
            return dict(values)
        grant,retired = times("issue_pcs"), times("retire_pcs")
        gaps[name] = min(retired[p]-grant[p] for p in grant)
    for opt in ("o1","o3"):
        hist = Counter()
        previous = None
        with (d/"fir"/core/opt/"retirements").open() as f:
            for r in csv.DictReader(f,delimiter=" "):
                if previous is not None:
                    hist[int(r["cycle"])-previous]+=1
                previous = int(r["cycle"]) if int(r["inst"],16)&127 == 35 else None
        yield [core,opt,gaps["mul"],gaps["fir-taps"],sum(hist.values()),hist[0],hist[1],hist[2]]


if __name__ == "__main__":
    out = csv.writer(sys.stdout,lineterminator="\n")
    out.writerow("core,opt,min_product,min_taps,stores,same,next,second".split(","))
    root = Path(sys.argv[1])
    for core in sys.argv[2:]:
        out.writerows(measure(core, root/core))
