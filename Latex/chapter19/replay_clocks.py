"""Pair original and repeated whole-core clock estimates independently of workload coverage."""
from collections import Counter
from decimal import Decimal as D
from hashlib import sha256
import json
import re


# The mapper serialized the fields of mapped_tt in this order.
FIELDS = ("netlist_sha256 standard_cells flops area_um2 electrical_violations "
          "minimum_hold_slack_ps r2r_ps r2r_MHz interface_ps all_ps all_MHz "
          "r2r_path all_path").split()
SOURCES = "6c9cce709863c42c9fc10982570e83902101cb694bb51abfc6c8fc7048773c0e"
TABLES = {"records": 68, "throughput": 5, "packed64": 12, "lsu": 10,
          "ports": 9, "stride64": 8, "rejoin64": 8, "carry64": 4,
          "retime64": 4, "deepfp": 1}
PANEL = (("fe", "Fetch/execute"), ("specu", "SpecuNyte"), ("sustained", "Sustained"),
         ("simul1", "SimulNyte 1"), ("pburst", "Pburst"), ("pivot64", "Pivot64"),
         ("span64", "Span64"), ("quay64", "Quay64"))


def require(test, label):
    if not test:
        raise ValueError(label)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def typed(row):
    def value(field, x):
        if field == "netlist_sha256":
            return x
        if field.endswith("_path"):
            return x.split(" -> ") if isinstance(x, str) else x
        if field in ("standard_cells", "flops", "electrical_violations"):
            return int(x)
        return float(x)
    return {f: value(f, row[f]) for f in FIELDS}


def authenticate(entry, m, tools):
    """Recreate the original mapper receipt, including its measured endpoint names."""
    key = entry["key"]
    receipt = dict(design=entry["top"], rtl_sha256=entry["rtl_sha256"], view="core",
                   sha256=tools, mapped_tt=m)
    data = (json.dumps(receipt, indent=2) + "\n").encode()
    require(sha256(data).hexdigest() == entry["receipt"], f"{key} mapper receipt")
    require(m["all_ps"] == max(m["r2r_ps"], m["interface_ps"]) and
            m["r2r_ps"] > 0 and m["area_um2"] > 0 and
            0 < m["flops"] < m["standard_cells"], f"{key} timing boundary")
    for kind in ("all", "r2r"):
        require(abs(1e6 / m[kind + "_ps"] - m[kind + "_MHz"]) <= 0.000001 and
                len(m[kind + "_path"]) == 2, f"{key} {kind} frequency or endpoints")


def reference(row, book=False):
    if book:
        return dict(rtl=row["rtl_sha256"], netlist=row["netlist_sha256"],
                    cells=row["cells"], flops=row["flops"], um2=row["area_um2"],
                    r2r_ps=D(1000) - D(str(row["r2r_slack_ps"])),
                    all_ps=D(1000) - D(str(row["all_path_slack_ps"])),
                    r2r_path=row["r2r_start"] + " -> " + row["r2r_end"],
                    all_path=row["all_path_start"] + " -> " + row["all_path_end"])
    return dict(rtl=row.get("rtl_manifest_sha256", row.get("rtl_sha256")),
                netlist=row["netlist_sha256"], cells=int(row["cells"]), flops=int(row["flops"]),
                um2=row["um2"], r2r_ps=D(row["r2r"]), all_ps=D(row["overall"]),
                r2r_path=row["r2r_from"] + " -> " + row["r2r_to"],
                all_path=row["overall_from"] + " -> " + row["overall_to"])


def original_maps(base, read):
    raw = json.loads((base / "records.json").read_bytes())["designs"]
    originals = {"records": {k: reference(r, True) for k, r in raw.items()}}
    for section in TABLES.keys() - {"records"}:
        group = originals[section] = {}
        for row in read(base / section / "timing.csv"):
            key = row["core" if section == "throughput" else "name"]
            if section == "throughput" and key in raw:
                continue
            if section == "deepfp":
                if key != "fp1":
                    continue
                meta = json.loads((base / section / "provenance.json").read_bytes())
                row.update(rtl_sha256=meta["rtl"], netlist_sha256=meta["netlist"])
            require(key not in group, f"Duplicate {key}")
            group[key] = reference(row)
        require(len(group) == TABLES[section], section)
    return originals


def assemble(base, read):
    root = base / "replay"
    require(digest(root / "clock_sources.csv") == SOURCES, "Changed map identities")
    entries = read(root / "clock_sources.csv")
    require(Counter(e["table"] for e in entries) == TABLES, "Missing family")
    original = original_maps(base, read)
    tools = json.loads((root / "inputs.json").read_bytes())["mapped_inputs"]
    maps = {}
    for rows, name, n in ((read(root / "mapping.csv"), "processor", 51),
                          (read(root / "clock_additions.csv"), "key", 66)):
        require(len(rows) == n, "Missing clock measurement")
        for row in rows:
            maps[row[name]] = row
    maps.update(json.loads((root / "cadence/receipts.json").read_bytes())["points"])
    fp = json.loads((root / "fp.json").read_bytes())
    maps["fp1"] = dict(fp["timing"], rtl_sha256=fp["rtl"], source=fp["revision"])
    require(len(maps) == len(entries) == len({m["netlist_sha256"] for m in maps.values()}),
            "Reused or missing netlist")
    pairs = {}
    for entry in entries:
        key = entry["key"]
        require(key not in pairs and re.fullmatch("[a-f0-9]{40}", entry["source"]), key)
        patch = digest(base / "lsu/page-select.patch") if key == "swiftc" else ""
        require(entry["patch"] == patch, f"{key} patch")
        old = original[entry["table"]][key]
        require(old["rtl"] == entry["prior_rtl"] and old["rtl"] != entry["rtl_sha256"]
                and old["all_ps"] >= old["r2r_ps"] > 0, f"{key} original")
        new = maps[key]
        for k in ("rtl_sha256", "source", "top", "revision", "receipt"):
            if k in new:
                require(new[k] == entry["source" if k == "revision" else k], f"{key} {k}")
        m = typed(new)
        authenticate(entry, m, tools)
        pair = dict(key=key, first_netlist=old["netlist"], repeat_netlist=m["netlist_sha256"])
        for k, f in (("r2r_ps", "r2r_ps"), ("all_ps", "all_ps"), ("um2", "area_um2"),
                     ("cells", "standard_cells"), ("flops", "flops"),
                     ("r2r_path", "r2r_path"), ("all_path", "all_path")):
            pair["first_" + k] = old[k]
            pair["repeat_" + k] = " -> ".join(m[f]) if k.endswith("_path") else D(str(m[f]))
        pairs[key] = pair
    return pairs


def render(base, read, csv_text):
    pairs = assemble(base, read)
    lines = [r"\newcommand{\ReplayClockRows}{%"]
    for key, name in PANEL:
        r = pairs[key]
        periods = [r[run + "_" + group + "_ps"] for group in ("r2r", "all")
                   for run in ("first", "repeat")]
        delta = 100 * (periods[1] / periods[0] - 1)
        lines.append(name + " & " + " & ".join(f"{x:,.4f}" for x in periods) +
                     f" & {delta:+.2f}" + r"\\")
    lines.append("}")
    return {"clock_pairs.csv": csv_text(list(pairs.values())),
            "clock_rows.tex": "\n".join(lines) + "\n"}
