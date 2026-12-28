"""Check the short integer multiplier comparisons independently of physical mapping."""
import argparse
import hashlib
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from scalar_zmmul import collect


HERE = Path(__file__).resolve().parent
EXPECTED = "3a618d3a28a9dda2f0cbe8b9946da8786577375ef287c858150ef7959e8da40e"


def whole_programs(work, stats):
    """Keep both RV32I controls and the separately compiled product image."""
    runs = []
    for name in collect.NAMES:
        for build in (["o1", "o3"] if name in collect.EXTRA else ["o1"]):
            f = Path(name) / (build + ".csv")
            base, = collect.read(work / "controls" / f)
            soft, hard = collect.read(work / "results" / f)
            if soft != base:
                raise ValueError(f"{f} changed an RV32I record")
            for variant, row in (("base", base), ("soft", soft), ("hard", hard)):
                folder = work / ("controls" if variant == "base" else "results")
                isa = "rv32i_zmmul" if variant == "hard" else "rv32i"
                if (row["core"], row["build"], row["isa"]) != (name, build, isa):
                    raise ValueError(f"{f} wrong machine, build or ISA")
                if max(map(int, row["hart_cycles"].split())) != int(row["cycles"]):
                    raise ValueError(f"{f} wrong completion time")
                collect.check_short(folder, row, stats)
                runs.append(dict(variant=variant, **row))
    return runs


def verify(records):
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "short.csv"
        collect.save(dest, records)
        data = dest.read_bytes()
    if hashlib.sha256(data).hexdigest() != EXPECTED or (
            records != collect.read(HERE / "scalar_zmmul/short.csv")):
        raise ValueError("Short captures disagree with the replay or the original ledger")
    return EXPECTED


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="exported KryptoNyte source")
    parser.add_argument("work", type=Path, help="directory with controls/ and results/")
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo / "tests/sim"))
    from smt_records import stats

    runs = whole_programs(args.work, stats)
    print(len(runs), "whole-program results", verify(runs))


if __name__ == "__main__":
    main()
