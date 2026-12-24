"""Add the two large-window receipts to the preceding product comparison."""
import argparse
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRODUCT = HERE.parent
FLOW = PRODUCT / "flow"
NEW = ("flow64", "pair64")


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def original(path, field="design"):
    return [r for r in rows(path) if r[field] not in NEW]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("comparison", "flow64", "pair64", "cadence", "probe", "selection"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    out = {}
    for name in ("totals", "micro", "time", "timing", "stages"):
        table = name + ".csv"
        key = "name" if name == "timing" else "design"
        data = rows(a.comparison / table)
        if original(FLOW / table, key) != [r for r in data if r[key] not in NEW]:
            raise ValueError(f"changed 32-entry control in {table}")
        out[FLOW / table] = data
    out[FLOW / "cadence.csv"] = original(FLOW / "cadence.csv") + rows(a.cadence / "cadence.csv")
    out[FLOW / "filter.csv"] = rows(a.cadence / "filter.csv")
    if original(FLOW / "filter.csv") != original(a.cadence / "filter.csv"):
        raise ValueError("changed filter control")
    for name in ("profiles.csv", "histograms.csv"):
        out[HERE / name] = rows(a.probe / name)
    out[HERE / "select.csv"] = rows(a.selection / "select.csv")
    archive, timing = PRODUCT / "archive.csv", PRODUCT / "timing.csv"
    out[archive], out[timing] = original(archive), original(timing)
    for core in NEW:
        runs = rows(getattr(a, core) / "z/runs.csv")
        if len(runs) != 45:
            raise ValueError("incomplete product suite")
        out[FLOW / (core + ".csv")] = runs
        dsp, = [r for r in runs if r["opt"]=="archive" and r["name"]=="dsp"]
        t, = [r for r in out[FLOW / "timing.csv"] if r["name"] == core]
        out[archive].append({k: core if k in ("core", "design") else dsp[k] for k in out[archive][0]})
        out[timing].append({k: core if k=="design" else t[k] for k in out[timing][0]})
    for path, data in out.items():
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, list(data[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)


if __name__ == "__main__":
    main()
