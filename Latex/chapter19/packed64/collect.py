"""Collect immutable witnesses for the packed RV32I + Zmmul measurements."""
import argparse
from collections import defaultdict
import json
import re
from decimal import Decimal
from pathlib import Path

from carry64.collect import counts, digest, read, save, span
from stride64.collect import CASES

BASE = "pivot64"
# parent, change, ROB, grant-to-use, load quota, pass store, pool, register cut,
# staged PRF, local selector, consumer already executing at validation.
FEATURES = {
    "ribbon64": (BASE, "instruction credits and fetch FIFO", 64, 5, 0, 0, 0, 0, 0, 0, 0),
    "weft64": ("ribbon64", "retry excess loads in scheduler", 64, 5, 1, 0, 0, 0, 0, 0, 0),
    "dash64": ("weft64", "validated response wake", 64, 2, 1, 0, 0, 0, 0, 0, 0),
    "step64": ("dash64", "continue after acknowledged store", 64, 2, 1, 1, 0, 0, 0, 0, 0),
    "pool64": ("step64", "oldest four from all slots", 64, 2, 1, 1, 1, 0, 0, 0, 0),
    "pool128": ("pool64", "double ROB and issue capacity", 128, 2, 1, 1, 1, 0, 0, 0, 0),
    "line64": ("step64", "register recovery and writes", 64, 3, 1, 1, 0, 1, 1, 0, 0),
    "silk64": ("line64", "local wake and validate selection", 64, 2, 1, 1, 0, 1, 1, 1, 0),
    "flight64": ("pool64", "register cut and bypass to execute", 64, 1, 1, 1, 1, 1, 0, 0, 1),
    "harp64": ("flight64", "speculative folded local history", 64, 1, 1, 1, 1, 1, 0, 0, 1),
    "turn64": ("harp64", "FIFO fall-through and correction admission", 64, 1, 1, 1, 1, 1, 0, 0, 1),
    "span64": ("turn64", "one adjacent Boolean or shift companion", 64, 1, 1, 1, 1, 1, 0, 0, 1),
}
COLUMNS = "parent change rob loadGap pace passStore pooled registerCut stageWrites localSelect aheadRead".split()
PRESETS = [BASE, *FEATURES]


def features(c):
    data = dict(zip(COLUMNS, FEATURES[c], strict=True))
    return dict(core=c, **data, width=4, prf=data["rob"]+48, fifo=16, products=4, stages=4,
                arithmeticGap=1, productGap=5, sq=8, reads=2, ras=8, direction="512x4" if c in ("harp64","turn64","span64") else "256x4",
                history=10 if c in ("harp64","turn64","span64") else 2, posted=0, refill=int(c in ("turn64","span64")), logic=int(c=="span64"))


def path_depth(layout, clock):
    """Count reported arcs between the launch and capture flops, including buffers."""
    report = layout/"r2r.rpt"
    cells = [s.split() for s in report.read_text().splitlines() if re.match(
        r"^\s*\d+\s+[\d.]+\s+[\d.]+\s+[\d.-]+\s+[\d.]+\s+[v^]", s)]
    if (len(cells)<2 or not cells[0][6].endswith(("/Q","/QN"))
            or max(int(r[0]) for r in cells)!=int(clock["peak_fanout"])):
        raise ValueError("unexpected register path: "+str(layout))
    peak = max(cells[1:], key=lambda r:Decimal(r[3]))
    return dict(core=clock["name"], arcs=len(cells)-1, max_arc_ps=peak[3],
                cell=peak[7].strip("()"), fanout=peak[0],
                sha256=digest(report))


def collect(root, out, presets=FEATURES, *, manifest=features, include_models=True, include_timing=True):
    out.mkdir(exist_ok=True, parents=True)
    groups = defaultdict(list)
    for c in presets:
        gates = ("checks/gate-", "checks/alu-", "pilot-", "fixtures-", "probes-", "")
        for stem in gates + (("map-",) if include_timing else ()):
            name = stem + c + ("" if stem else "-gu") + ".rc"
            if (root / name).read_text().strip() != "0":
                raise ValueError("unverified " + name)
        groups["manifest"].append(dict(**manifest(c), revision=(root/(c+".sha")).read_text().strip(),
                                       gate=(root/"checks"/(c+".sha")).read_text().strip()))
        for case in CASES:
            folder = root/"cm"/c/case
            r = json.loads((folder/"verified.json").read_text())
            whole, meter = counts(folder/"rtl.log"), counts(folder/"meter")
            if (not meter or whole["result"] != 1 or whole["cycles"] != r["total"]
                    or any(r[k] != v for k, v in meter.items())
                    or any(whole[k] != v for k, v in r.items() if k.startswith("ram"))):
                raise ValueError(str(folder))
            if not manifest(c)["logic"]:
                meter["linked"] = 0
            header = ("core", "key", "image", "trace", "retired", "cycles", "total")
            detail = ("retired", "loads", "stores", "ramHit", "ramCommitted", "simultaneous", "duringWait")
            groups["observed"].append(dict(**{k:r[k] for k in header}, **meter,
                                          **{"whole_"+k:whole[k] for k in detail}))
        data = root/"run"/c
        for r in read(data/"products/products.csv"):
            groups["products"].append(span(data/"products"/r["name"], c, r))
        for r in read(data/"fir/fir.csv"):
            trace = data/"fir"/c/r["opt"]/"rtl.raw"
            stats = counts(trace.with_name("rtl.log"))
            if digest(trace) != r["trace"] or stats["result"] != 1 or stats["cycles"] != int(r["cycles"]):
                raise ValueError("filter image or result")
            groups["fir"].append(dict(**r, whole_retired=stats["retired"]))
        groups["ports"] += read(data/"fir/ports.csv")
        groups["integer"] += read(root/"alu"/c/"integer.csv")
        groups["memory"] += read(root/"micro"/c/"micro.csv")
        for trial in ("isolated", "cumulative"):
            groups["probes"] += [dict(test=trial, **r) for r in read(root/"probes"/c/(trial+".csv"))]
        if not include_timing:
            continue
        clock, = read(root/(c+"-clock.csv"))
        layout = root/"mapped"/c
        if (digest(layout/"rtl.sha256") != clock["rtl_manifest_sha256"]
                or digest(layout/"netlist.v") != clock["netlist_sha256"]
                or (layout/"rtl.sha256").read_bytes() != (root/"checks"/(c+".rtl")).read_bytes()):
            raise ValueError("mismatched gate, RTL or map")
        groups["timing"].append(clock)
        groups["depth"].append(path_depth(layout,clock))
    if include_models:
        for case in CASES:
            for key in ("path", "direction", "hashed", "links"):
                groups[key] += [dict(key=case, **r) for r in read(root/(case+"-"+key+".csv"))]
    for name, rows in groups.items():
        save(out/(name+".csv"), rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    collect(args.root, args.destination)
