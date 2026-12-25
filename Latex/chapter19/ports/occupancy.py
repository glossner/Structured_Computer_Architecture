"""Recover two existing Paced counters without rerunning the control."""
import argparse
import json
from pathlib import Path
from collect import HERE, counts, rows, save


def recover(suite, output):
    measured = []
    for ref in rows(HERE.parent / "lsu/hardware.csv"):
        if ref["core"] != "paceds":
            continue
        folder = suite / ref["opt"] / ref["name"]
        run = json.loads((folder / "checked.json").read_bytes())
        raw = counts(folder / "rtl.log")
        if any(str(run[k]) != v for k,v in ref.items()) or any(run[k] != v for k,v in raw.items()):
            raise ValueError(f"changed Paced control {folder}")
        measured.append({k:run[k] for k in
                         ("core","opt","name","trace","cycles","occupiedRows","pending")})
    if len(measured) != 45:
        raise ValueError("expected 45 Paced inputs")
    save(output, measured)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path, help="path to corrected suite/paceds")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    recover(args.suite, args.output)
