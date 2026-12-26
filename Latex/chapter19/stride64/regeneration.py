"""Compare measured and integrated generated RTL without ignoring logic changes."""
import argparse
import csv
import hashlib
from pathlib import Path
import re

IDENT = r"[a-zA-Z_$][a-zA-Z_0-9$]*"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest(folder):
    return "".join(f"{digest(p)}  {p.name}\n" for p in sorted(folder.glob("*.sv")))


def compare(a, b):
    def words(data):
        return re.findall(IDENT + r"|[^a-zA-Z_0-9$\s]|\d+", data)

    x,y = words(a),words(b)
    pairs = set(zip(x,y))
    if len(x) != len(y) or len(pairs) != len(set(x)) or len(pairs) != len(set(y)):
        raise ValueError("tokens do not correspond one-to-one")
    if a.split(");",1)[0] != b.split(");",1)[0]:
        raise ValueError("changed module header")
    changes = [(left,right) for left,right in pairs if left != right]
    for left,right in changes:
        for text, name in ((a,left),(b,right)):
            if not re.fullmatch(IDENT, name) or not re.search(
                    r"\b(?:wire|reg|logic)\s+(?:\[\d+:0\]\s+)?" + re.escape(name) + r"\b", text):
                raise ValueError(f"unexpected change {name}")
    return len(changes)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("core")
    p.add_argument("original",type=Path)
    p.add_argument("integrated",type=Path)
    args = p.parse_args()
    with Path(__file__).with_name("regeneration.csv").open() as f:
        row, = [r for r in csv.DictReader(f) if r["core"] == args.core]
    for key, path in (("measured",args.original),("current",args.integrated)):
        if hashlib.sha256(manifest(path).encode()).hexdigest() != row[key]:
            raise ValueError(f"unexpected {key} generated file hashes")
    main = "RiscvSpeculative.sv"
    for file in args.original.glob("*.sv"):
        if file.name != main and digest(file) != digest(args.integrated/file.name):
            raise ValueError(file)
    n = compare((args.original/main).read_text(),(args.integrated/main).read_text())
    if n != int(row["renames"]) or row["bijection"] != "True":
        raise ValueError(row)
    print(args.core, n, "internal renames")


if __name__ == "__main__":
    main()
