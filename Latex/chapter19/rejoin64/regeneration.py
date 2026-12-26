"""Compare original and integrated elaborations against their recorded hashes."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

from carry64.collect import read
from stride64.regeneration import compare, digest, manifest


def verify(core, original, integrated):
    rows = read(Path(__file__).with_name("regeneration.csv"))
    row, = (r for r in rows if r["core"] == core)
    for name, path in (("measured", original), ("current", integrated)):
        if sha256(manifest(path).encode()).hexdigest() != row[name]:
            raise ValueError(f"{core} {name} file hashes differ")
    main = "RiscvSpeculative.sv"
    for f in original.glob("*.sv"):
        if f.name != main and digest(f) != digest(integrated/f.name):
            raise ValueError(f"changed file {f.name}")
    count = compare((original/main).read_text(), (integrated/main).read_text())
    if count != int(row["renames"]):
        raise ValueError(f"unexpected internal renames in {core}")
    print(core, count, "internal renames")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("core")
    parser.add_argument("original", type=Path)
    parser.add_argument("integrated", type=Path)
    args = parser.parse_args()
    verify(args.core, args.original, args.integrated)
