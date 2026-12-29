"""Separate adding the multiplier from using it. Keep all three machine/image pairs."""
from decimal import Decimal as D
from hashlib import sha256
import json
import re


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_map(point):
    for field in ("rtl_sha256", "netlist_sha256"):
        require(re.fullmatch("[0-9a-f]{64}", point[field]), field)
    require(point["standard_cells"] > point["flops"] > 0 and point["area_um2"] > 0,
            "Mapped core")
    for key in ("r2r", "all"):
        ps = D(str(point[key + "_ps"]))
        require(ps > 0 and abs(D(10**6) / ps - D(str(point[key + "_MHz"]))) <= D("0.000001"),
                f"Period disagrees with frequency for {key}")
        require(len(point[key + "_path"]) == 2 and all(point[key + "_path"]), "Missing endpoint")
    require(point["all_ps"] == max(point["r2r_ps"], point["interface_ps"]), "Path boundary")


def estimate(cycles, period):
    return int(cycles) * D(str(period)) / 10**6  # ps to microseconds


def compare(data, runs, first):
    groups = {(g["core"], g["build"]) for g in first}
    require(len(groups) == len(first) == 29, "Unique groups")
    require({k for k, _ in groups} == set(data) and len(data) == 25, "Mapped core inventory")
    for core, designs in data.items():
        for side in ("control", "product"):
            check_map(designs[side])
        for field in ("rtl", "rtl_sha256", "netlist_sha256"):
            require(designs["control"][field] != designs["product"][field], f"Reused {core} {field}")
    keyed = {(r["core"], r["build"], r["variant"]): r for r in runs}
    require(len(keyed) == len(runs) == 3 * len(first), "Three distinct executions")
    result, images = [], {}
    for g in first:
        core, build = g["core"], g["build"]
        base, soft, hard = [keyed[core, build, v] for v in ("base", "soft", "hard")]
        require(dict(base, variant="soft") == soft, "Changed execution of the original image")
        row = dict(core=core, build=build, harts=g["harts"])
        for run, side in ((base, "control"), (soft, "product"), (hard, "product")):
            v = run["variant"]
            prefix = "z" if v == "hard" else "base"
            require(run["isa"] == ("rv32i_zmmul" if v == "hard" else "rv32i"), "ISA")
            harts = int(g["harts"])
            finishes = [int(c) for c in run["hart_cycles"].split()]
            require(run["harts"] == g["harts"] and len(finishes) == harts
                    and min(finishes) > 0 and max(finishes) == int(run["cycles"]), "Hart finish")
            require(run["cycles"] == g[prefix + "_cycles"]
                    and run["retired"] == g[prefix + "_retired"], "First execution")
            count, remainder = divmod(int(run["retired"]), harts)
            sample = (run["image"], run["trace"], count)
            require(not remainder and images.setdefault((build, run["isa"]), sample) == sample,
                    "Same image and trace per hart")
            for key, suffix in (("r2r_ps", "_us"), ("all_ps", "_all_us")):
                row[v + suffix] = estimate(run["cycles"], data[core][side][key])
        for key, suffix in (("r2r", "_us"), ("all", "_all_us")):
            row[key + "_speedup"] = f"{row['base' + suffix] / row['hard' + suffix]:.6f}"
        result.append(row)
    require(len(images) == len({x[0] for x in images.values()}) == 4, "Four distinct images")
    return result


def render(base, rows, csv_text):
    original = base / "scalar_zmmul"
    other = base / "replay"
    manifest = json.loads((other / "multipliers.json").read_text())
    require(manifest["source"] == "0023171fbbd33b09d96406afdda796a14cf42303"
            and manifest["procedure"] == "ea1e7d13c75ae8ad53a772d4e12bcd21f79cd2b1",
            "Hardware version and mapping scripts")
    require(manifest["mapped_inputs"] == json.loads((other / "inputs.json").read_text())["mapped_inputs"],
            "Tools and constraints")
    for key, name in (("runs", "short.csv"), ("controls", "comparisons.csv")):
        require(sha256((original / name).read_bytes()).hexdigest() == manifest[key], name)
    times = compare(manifest["measurements"], rows(original / "short.csv"),
                    rows(original / "comparisons.csv"))
    panel = []
    for core, name in (("simul1", "SimulNyte (1 hart)"), ("tag", "Tag")):
        row, = [r for r in times if r["core"] == core and r["build"] == "o1"]
        points = manifest["measurements"][core]
        fields = [D(str(points[k]["r2r_ps"])) for k in ("control", "product")]
        fields.extend(row[k] for k in ("base_us", "soft_us", "hard_us"))
        panel.append(name + " & " + " & ".join(f"{f:,.2f}" for f in fields) + r"\\")
    return {"multiplier_times.csv": csv_text(times), "multiplier_rows.tex": "\n".join(panel) + "\n"}


def verify_receipts(manifest, directory):
    """Compare a fresh replay_point.py receipt for each side with its own reference."""
    for core, point in manifest["measurements"].items():
        for side in ("control", "product"):
            receipt = directory / f"{core}-{side}" / "receipt.json"
            rtl = point[side]
            metrics = {k: v for k, v in rtl.items() if k not in {"rtl", "rtl_sha256"}}
            expected = dict(design=point["top"], rtl_sha256=rtl["rtl_sha256"],
                            view="core", sha256=manifest["mapped_inputs"], mapped_tt=metrics)
            require(expected == json.loads(receipt.read_text()), str(receipt))


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="ASAP7_OUT containing core-control and core-product runs")
    args = parser.parse_args()
    path = Path(__file__).resolve().parent / "replay/multipliers.json"
    verify_receipts(json.loads(path.read_text()), args.directory)
    print("All 50 control and product receipts match.")
