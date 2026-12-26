"""Classify regenerated file manifests. Never transfer prior timing by inference."""
import hashlib
from pathlib import Path
import sys

from stride64.regeneration import compare, manifest, digest


def classify(measured, current):
    left, right = manifest(measured), manifest(current)
    if not left or not right:
        raise ValueError("missing generated SystemVerilog")
    hashes = [hashlib.sha256(h.encode()).hexdigest() for h in (left,right)]
    if left == right:
        return *hashes, "identical", 0
    count = 0
    if {p.name for p in measured.glob("*.sv")} == {p.name for p in current.glob("*.sv")}:
        try:
            for a in measured.glob("*.sv"):
                b = current/a.name
                if digest(a)!=digest(b):
                    count += compare(a.read_text(), b.read_text())
            return *hashes, "renamed", count
        except ValueError:
            pass
    return *hashes, "distinct", ""


if __name__ == "__main__":
    print(*classify(*map(Path, sys.argv[1:])), sep=",")
