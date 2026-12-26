"""Collect IPC-only experiments. No synthesis data are imported or inferred."""
import argparse
from pathlib import Path
import json
from carry64.collect import counts, digest, read, save
from packed64.collect import collect, features as previous, CASES

PARENT = "span64"
TRIALS = ["braid64", "knot64"]


def features(c):
    row = previous(PARENT)
    row.update(core=c, readBlocks=2, cascade=int(c=="knot64"),
               parent="braid64" if c=="knot64" else PARENT,
               change="two-input chaining" if c=="knot64" else "validated second fetch packet")
    return row


def extract(root, out):
    collect(root, out, TRIALS, manifest=features, include_models=False, include_timing=False)
    for flag in ("second.rc", "checks/baseline.rc"):
        if (root/flag).read_text().strip() != "0":
            raise ValueError("gate "+flag)
    extra = []
    for key in CASES:
        folder = root/"cm"/PARENT/key
        timed = counts(folder/"meter")
        verified = json.loads((folder/"verified.json").read_text())
        full = counts(folder/"rtl.log")
        if full["result"]!=1 or full["cycles"]!=verified["total"] or any(
                verified[k]!=v for k,v in timed.items()):
            raise ValueError("baseline repeat "+key)
        extra.append(dict(core=PARENT, key=key, **timed))
    save(out/"repeat.csv", extra)
    save(out/"sensitivity.csv", [dict(key=key, **r) for key in CASES
                                 for r in read(root/"study"/(key+".csv"))])
    save(out/"rtl.csv", [dict(core=c, manifest=digest(root/"checks"/(c+".rtl"))) for c in TRIALS])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("out",type=Path)
    args = p.parse_args()
    extract(args.root,args.out)
