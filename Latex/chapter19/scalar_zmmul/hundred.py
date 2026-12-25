"""Run or recheck Tag with products, sharing only verified GU reference inputs."""
import argparse
import csv
import json
from pathlib import Path
import sys

STUDY = Path(__file__).resolve().parent.parent / "coremark"
sys.path.insert(0, str(STUDY))
import experiment as e


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="original 100-iteration build directory")
    parser.add_argument("--check", action="store_true", help="verify existing RTL outputs only")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("reference checks require Python assertions")
    src = args.reference.resolve()
    if src == e.W.resolve():
        raise ValueError("keep the baseline and Tag+Z runs separate")
    with (STUDY / "observed.csv").open() as stream:
        flow = {r["key"]: r for r in csv.DictReader(stream)}
    for key in ("gzu", "gzu-validation"):
        d = e.W / key
        if not args.check:
            d.mkdir(parents=True, exist_ok=False)
            for name in ("code.bin", "code.elf", "ref.json", "spike.raw"):
                (d / name).symlink_to(src / key / name)
            meta = dict(e.load(src / key, "build.json"), core="tag")
            (d / "build.json").write_text(json.dumps(meta))
        for name in ("code.bin", "code.elf", "ref.json", "spike.raw"):
            if not (d / name).samefile(src / key / name):
                raise ValueError(f"unexpected reference file {d / name}")
        ref = e.verify_ref(key)
        if ref["image"] != flow[key]["image"] or e.load(d, "build.json")["core"] != "tag":
            raise ValueError(f"wrong GU inputs {key}")
        if not args.check:
            e.run_rtl(key)
        row = e.check_rtl(key)
        if any(str(row[f]) != flow[key][f] for f in ("image", "trace", "begin", "end", "retired")):
            raise ValueError(f"GU comparison failed for {key}")
        if args.check:
            if row != e.load(d, "checked.json"):
                raise ValueError(f"stale counters for {key}")
        else:
            (d / "checked.json").write_text(json.dumps(row, indent=2) + "\n")
        print(key, row["retired"], row["cycles"], row["trace"])


if __name__ == "__main__":
    main()
