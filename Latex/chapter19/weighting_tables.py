"""Generate the Embench and CoreMark panels from counts, never rounded IPC."""

import csv
import re
from pathlib import Path
from statistics import geometric_mean

HERE = Path(__file__).resolve().parent


def rows(name):
    with (HERE / name).open() as f:
        return list(csv.DictReader(f))


def read():
    return dict(blocks=rows("ilp/embench.csv"), runs=rows("ilp/coremark.csv"),
                tag=[r for r in rows("throughput/suite.csv") if r["core"] == "tag"],
                flow=[r for r in rows("products/flow/flow.csv") if r["name"] != "fir"],
                observations=rows("ilp/observations.csv"))


def require(ok, context):
    if not ok:
        raise ValueError(context)


def macro(name, lines):
    return "\\newcommand{\\" + name + "}{%\n" + "".join(
        " & ".join(line) + r" \\" + "\n" for line in lines) + "}\n"


def total(rs, key):
    return sum(int(r[key]) for r in rs)


def panel(label, rs):
    n, c = total(rs, "retired"), total(rs, "cycles")
    gm = geometric_mean(int(r["retired"]) / int(r["cycles"]) for r in rs)
    return [label, str(len(rs)), f"{n:,}", f"{c:,}", f"{n/c:.4f}", f"{gm:.4f}"]


def blocks(data):
    tag = {r["name"]: r for r in data["tag"] if r["build"] == "o1"}
    flow = {r["name"]: r for r in data["flow"] if r["opt"] == "o1"}
    names = set(flow) - {"coremark", "dhrystone"}
    require(len(names) == 19 and len(flow) == 21 and set(tag) == set(flow) | {"rv32i_bench"},
            "O1 cohorts")
    baseline = {r["program"]: r for r in data["observations"] if r["build"] == "o1"}
    models, hardware = [], [panel("Tag, original", tag.values())]
    require(len(data["blocks"]) == 38, "Embench count")
    for isa, label, hw in [("rv32i", "Tag", tag), ("rv32i_zmmul", "Flow32", flow)]:
        rs = [r for r in data["blocks"] if r["isa"] == isa]
        require({r["name"] for r in rs} == names, isa)
        for r in rs:
            ref = hw[r["name"]]
            require(r["image"] == ref.get("image_sha256", ref.get("sha256"))
                    and r["trace"] == ref.get("trace", ref.get("trace_sha256"))
                    and r["dwords"] == ref["retired"], (isa, r["name"]))
            if isa == "rv32i":
                old = baseline[r["name"]]
                require(all(r[k] == old[k] for k in r if k not in ("name", "isa", "image", "trace")),
                        ("prior scan", r["name"]))
            for p in "sd":
                groups = [int(r[f"{p}ren4g{i}"]) for i in range(1, 5)]
                require(sum(i * n for i, n in enumerate(groups, 1)) == int(r[p + "words"])
                        and 0 < int(r[p + "blocks"]) <= sum(groups), (p, r["name"]))
            require(0 < int(r["w4n32"]) <= int(r["latFour"])
                    and int(r["dwords"]) <= 4 * int(r["w4n32"]), r["name"])
        s, d = total(rs, "swords"), total(rs, "dwords")
        gs, gd = [sum(total(rs, f"{p}ren4g{i}") for i in range(1, 5)) for p in "sd"]
        rates = [s / total(rs, "sblocks"), d / total(rs, "dblocks"), s / gs, d / gd,
                 d / total(rs, "w4n32"), d / total(rs, "latFour")]
        models.append(["RV32I" if isa == "rv32i" else "+Zmmul", *[f"{x:.3f}" for x in rates]])
        hardware.append(panel(label + ", common", [hw[k] for k in sorted(flow)]))
        hardware.append(panel(label + ", Embench", [hw[k] for k in sorted(names)]))
    return macro("WeightRows", hardware) + macro("EmbenchRows", models)


def coremark(data):
    tag = {r["build"]: r for r in data["tag"] if r["name"] == "coremark"}
    flow = {r["opt"]: r for r in data["flow"] if r["name"] == "coremark"}
    original = {r["build"]: r for r in data["observations"] if r["program"] == "coremark"}
    periods = {r["core"]: float(r["r2r"]) for r in rows("throughput/timing.csv")}
    periods.update({r["name"]: float(r["r2r"]) for r in rows("products/flow/timing.csv")})
    builds = dict(o1="O1", o3="O3", runtime="U")
    order = [(c, b) for c in ("tag", "mulflow") for b in builds]
    require([(r["core"], r["build"]) for r in data["runs"]] == order, "CoreMark pairs")
    result = []
    for r in data["runs"]:
        core, b = r["core"], r["build"]
        require([r[k] for k in ("seedcrc", "crclist", "crcmatrix", "crcstate", "crcfinal")]
                == ["e9f5", "e714", "1fd7", "8e3a", "e714"], ("CRC", core, b))
        require(all(re.fullmatch("[0-9a-f]{64}", r[k]) for k in ("image", "trace")),
                ("digest", core, b))
        if core == "tag":
            old = original[b]
            require((r["image"], r["trace"], r["retired"], r["text"]) ==
                    (old["image_sha256"], old["trace_sha256"], old["retired"], old["code_B"]), b)
        if b != "runtime":
            ref = (tag if core == "tag" else flow)[b]
            require(r["image"] == ref.get("image_sha256", ref.get("sha256"))
                    and r["trace"] == ref.get("trace", ref.get("trace_sha256"))
                    and r["cycles"] == ref["cycles"] and r["retired"] == ref["retired"],
                    ("CoreMark baseline", core, b))
            require(all(r[k] == ref[k] for k in ("redirects", "robFull")), (core, b))
        n, c = int(r["retired"]), int(r["cycles"])
        result.append(["Tag" if core == "tag" else "Flow32", builds[b],
                       f"{int(r['text']):,}", f"{n:,}", f"{c:,}", f"{n/c:.4f}",
                       f"{c * periods[core] / 1e6:.2f}"])
    return macro("CoremarkRows", result)


def render(data):
    return blocks(data) + coremark(data)
