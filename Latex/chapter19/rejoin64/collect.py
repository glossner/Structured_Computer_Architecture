"""Collect compact, checked measurements from the Spark64 controls."""
import argparse
from collections import defaultdict
from pathlib import Path

from carry64.collect import counts, digest, read, save, span
from stride64.collect import profile, timer, CASES

HERE = Path(__file__).resolve().parent
BASE = "spark64"
PARENTS = {
    "rejoin64": (BASE, "checkpoint stagedCut"),
    "splice64": (BASE, "splice"),
    "weave64": ("rejoin64", "splice"),
    "chain64": ("weave64", "leadInteger"),
    "reach64": ("weave64", "resumeSuffix serviceTurn"),
    "bridge64": ("reach64", "targetFetch"),
    "shelter64": ("bridge64", "spareRead"),
    "pivot64": ("shelter64", "prepareTurn"),
}
PRESETS = [BASE, *PARENTS]


def collect(root, dest, presets=PRESETS[1:]):
    dest.mkdir(exist_ok=True, parents=True)
    groups = defaultdict(list)
    base, = (r for r in read(HERE.parent/"stride64/manifest.csv") if r["core"] == BASE)
    for c in presets:
        for stem in (f"checks/gate-{c}", f"checks/alu-{c}", f"pilot-{c}", f"map-{c}", f"{c}-gu"):
            if (root/(stem+".rc")).read_text().strip() != "0":
                raise ValueError("incomplete gate "+stem)
        parent, added = PARENTS[c]
        m = dict(base, core=c, parent=parent, adds=added,
                 revision=(root/(c+".sha")).read_text().strip(),
                 gate=(root/"checks"/(c+".sha")).read_text().strip(),
                 checkpoint=int(c!="splice64"), stagedCut=int(c!="splice64"),
                 splice=int(c!="rejoin64"), intRetry=int(c=="chain64"),
                 resume=int(c in ("reach64","bridge64","shelter64","pivot64")),
                 serviceTurn=int(c in ("reach64","bridge64","shelter64","pivot64")), targetFetch=int(c in ("bridge64","shelter64","pivot64")),
                 spareRead=int(c in ("shelter64","pivot64")), prepareTurn=int(c=="pivot64"))
        groups["manifest"].append(m)
        issue, functions, hot = profile(root, c)
        groups["issue"].append(issue)
        groups["functions"] += functions
        groups["hot"] += hot
        for key in CASES:
            src = root/"cm"/c/key
            groups["observed"].append(timer(src))
            stats = counts(src/"rtl.log")
            joined = src/"meter.join"
            q = joined.read_text().split() if joined.exists() else []
            if q[::2] != ["crossings","borrowed","pairs"] and (c!="rejoin64" or q):
                raise ValueError("missing crossing counts")
            p = [int(r["redirect"]) for r in read(src/"meter.pc")]
            groups["events"].append(dict(core=c, key=key, committed=sum(p),
                crossings=int(q[1]) if q else 0, borrowed=int(q[3]) if q else 0,
                pairs=int(q[5]) if q else 0, whole_repairs=stats.get("repairs",0),
                whole_surviving=stats.get("repairedMisses",0), whole_late=stats.get("late",stats["redirects"])))
        d = root/"run"/c
        for r in read(d/"products/products.csv"):
            groups["products"].append(span(d/"products"/r["name"], c, r))
        for r in read(d/"fir/fir.csv"):
            trace = d/"fir"/c/r["opt"]/"rtl.raw"
            stats = counts(trace.with_name("rtl.log"))
            if digest(trace) != r["trace"] or stats["result"] != 1 or stats["cycles"] != int(r["cycles"]):
                raise ValueError("C filter stream or status")
            row = dict(r, whole_retired=stats["retired"])
            row.setdefault("shared_entry", "0")
            row.setdefault("shared_return", "0")
            groups["fir"].append(dict(sorted(row.items())))
        groups["ports"] += read(d/"fir/ports.csv")
        groups["integer"] += read(root/"alu"/c/"integer.csv")
        groups["memory"] += read(root/"micro"/c/"micro.csv")
        for trial in ("isolated","cumulative"):
            groups["probes"] += [dict(test=trial, **r) for r in read(root/"probes"/c/(trial+".csv"))]
        clock, = read(root/(c+"-clock.csv"))
        layout = root/"mapped"/c
        if (digest(layout/"rtl.sha256") != clock["rtl_manifest_sha256"]
                or digest(layout/"netlist.v") != clock["netlist_sha256"]
                or (layout/"rtl.sha256").read_bytes() != (root/"checks"/(c+".rtl")).read_bytes()):
            raise ValueError("mismatched RTL or map")
        groups["timing"].append(clock)
    for name, data in groups.items():
        save(dest/(name+".csv"), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    collect(args.root, args.dest)
