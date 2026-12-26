"""Compact the checked drivers' logs, keeping the original timer and hashes."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from carry64.collect import counts, digest, read, save, span

HERE = Path(__file__).resolve().parent
PRESETS = "pulse64 stride64 jet64 prism64 sprint64 trim64 glide64 crest64 spark64".split()
CASES = ("gzu", "gzu-validation")


def timer(d):
    row = json.loads((d/"verified.json").read_text())
    log, timed = counts(d/"rtl.log"), counts(d/"meter")
    if (log["result"] != 1 or log["cycles"] != row["total"] or not timed
            or any(row[k] != v for k, v in timed.items())
            or any(k.startswith("ram") and log[k] != v for k, v in row.items())):
        raise ValueError(f"inconsistent timer or whole trace at {d}")
    fields = read(HERE.parent/"carry64/observed.csv")[0]
    return {k: (log[k[6:]] if k.startswith("whole_") else row[k]) for k in fields}


def profile(root, core):
    d = root/"cm"/core/"gzu"
    tokens = (d/"meter.issue").read_text().split()
    if tokens[:5:2] != ["advance", "hold", "lost"] or tokens[9] != "readyBanks":
        raise ValueError("unknown issue layout")
    slots = dict(core=core, advance=tokens[1], hold=tokens[3],
                 redirect=tokens[5], vacant=tokens[6], unavailable=tokens[7], denied=tokens[8],
                 **{f"ready{i}": k for i, k in enumerate(tokens[10:])})
    names = {int(w[0], 16): w[2] for line in (root/"profile/gu.nm").read_text().splitlines()
             if len(w := line.split()) == 3 and w[1] == "T"}
    def symbol(pc):
        u = int(pc, 16)
        return names[max(x for x in names if x <= u)] if u != 0x80010000 else "other"

    groups = defaultdict(Counter)
    pcs = read(d/"meter.pc")
    for row in pcs:
        groups[symbol(row["pc"])].update({k:int(v) for k,v in row.items() if k != "pc"})
    functions = [dict(core=core, name=k, clocks=v["empty"]+v["lead"], **v)
                 for k, v in sorted(groups.items())]
    hot = set()
    for key in ("empty", "retired", "redirect", "grants", "loadEdges"):
        hot.update(r["pc"] for r in sorted(pcs, key=lambda r: -int(r[key]))[:10])
    return slots, functions, [dict(core=core, name=symbol(r["pc"]), **r)
                               for r in pcs if r["pc"] in hot]


def collect(root, dest, presets=PRESETS):
    dest.mkdir(exist_ok=True, parents=True)
    groups = defaultdict(list)
    for c in presets:
        s, f, hot = profile(root, c)
        groups["issue"].append(s)
        groups["functions"] += f
        groups["hot"] += hot
        gu = timer(root/"cm"/c/"gzu")
        if c == "pulse64":
            archived = read(HERE.parent/"carry64/observed.csv")[0]
            if archived != {k:str(v) for k,v in gu.items()}:
                raise ValueError("instrumented control differs from prior study")
            continue
        groups["observed"] += [gu, timer(root/"cm"/c/"gzu-validation")]
        d = root/"run"/c
        for r in read(d/"products/products.csv"):
            groups["products"].append(span(d/"products"/r["name"], c, r))
        for r in read(d/"fir/fir.csv"):
            t = d/"fir"/c/r["opt"]/"rtl.raw"
            stats = counts(t.with_name("rtl.log"))
            if digest(t) != r["trace"] or stats["result"] != 1 or stats["cycles"] != int(r["cycles"]):
                raise ValueError("C filter mismatch")
            groups["fir"].append(dict(**r, whole_retired=stats["retired"]))
        groups["ports"] += read(d/"fir/ports.csv")
        groups["memory"] += read(root/"micro"/c/"micro.csv")
        for trial in ("isolated", "cumulative"):
            groups["probes"] += [dict(test=trial, **r) for r in read(root/"probes"/c/(trial+".csv"))]
        clock, = read(root/(c+"-clock.csv"))
        layout = root/"mapped"/c
        if (digest(layout/"rtl.sha256") != clock["rtl_manifest_sha256"]
                or digest(layout/"netlist.v") != clock["netlist_sha256"]
                or (layout/"rtl.sha256").read_bytes() != (root/"checks"/(c+".rtl")).read_bytes()):
            raise ValueError("inconsistent RTL, map or timer")
        groups["timing"].append(clock)
    groups["integer"] = [r for r in read(root/"addi/integer.csv") if r["core"] in presets]
    groups["direction"] = read(root/"profile/direction.csv")
    path = defaultdict(Counter)
    for r in read(root/"profile/path.csv"):
        pc = int(r.pop("pc"),16)
        path[pc].update({k:int(v) for k,v in r.items()})
    names = {int(w[0],16):w[2] for line in (root/"profile/gu.nm").read_text().splitlines()
             if len(w := line.split()) == 3 and w[1]=="T"}
    by_name = defaultdict(Counter)
    for pc,v in path.items():
        by_name[names[max(x for x in names if x<=pc)]].update(v)
    groups["linked"] = [dict(name=k, **v) for k,v in sorted(by_name.items())]
    for name,data in groups.items():
        save(dest/(name+".csv"), data)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    collect(args.root, args.output)
