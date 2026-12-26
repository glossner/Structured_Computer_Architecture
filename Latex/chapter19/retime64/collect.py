"""Extract the registered-read trials without rewriting any baseline receipts."""
import argparse
from pathlib import Path

from carry64.collect import digest, read, save
from packed64.collect import collect as collect_runs, features as span_features

PARENT = "span64"
TRIALS = {
    "arc64": ("span64", "register two response and eleven write ports", 0, 0),
    "bay64": ("arc64", "stripe oldest selection and decode resident wakes", 1, 0),
    "cove64": ("bay64", "parallel circular ranks and local tag comparisons", 1, 1),
    "quay64": ("arc64", "segment ranks and qualify tentative offers at grant", 0, 0),
}
BUDGETS = [PARENT, *TRIALS]


def features(core):
    parent, change, striped, parallel = TRIALS[core]
    return dict(span_features(PARENT), core=core, parent=parent, change=change,
                loadGap=2, stageWrites=1, registeredRead=1, striped=striped,
                parallelRank=parallel, prefixRank=int(core=="quay64"),
                candidatesPerBank=16 if striped else 64)


def collect(root, out, trials=TRIALS):
    collect_runs(root, out, trials, manifest=features, include_models=False)
    budgets, arcs = [], []
    for c in [PARENT, *trials]:
        budgets.extend(read(root/"groups"/c/"families.csv"))
        arcs.extend(dict(core=c, **r) for r in read(root/"analysis"/(c+".csv")))
    save(out/"families.csv", budgets)
    save(out/"arcs.csv", arcs)
    witnesses = []
    for a,b in (("bay64","cove64"), ("arc64","quay64")):
        if a not in trials or b not in trials:
            continue
        for program in ("o1","o3","fir-sliding","fir-taps","mul","halves","recurrence","mul-add"):
            def path(c):
                base = root/"run"/c
                if program.startswith("o"):
                    return base/"fir"/c/program/"execution"
                return base/"products"/program/"grant.txt"
            sha = digest(path(a))
            if not path(a).stat().st_size or sha != digest(path(b)):
                raise ValueError("different issue schedules for "+program)
            witnesses.append(dict(first=a, second=b, program=program, sha256=sha))
    if witnesses:
        save(out/"schedules.csv", witnesses)
    save(out/"regeneration.csv", [r for r in read(root/"checks/preserved.csv")
                                  if r["core"] in [PARENT,*trials]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    collect(args.root, args.destination)
