"""Recompute the 19 + 19 block counts from external ELFs and retirements."""

import csv
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

import image

HERE = Path(__file__).resolve().parent
FIELDS = [p + suffix for p in "sd" for suffix in
          ("words", "blocks", "ren4g1", "ren4g2", "ren4g3", "ren4g4")]
FIELDS += ["w4n32", "latFour"]


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def programs():
    with (HERE / "observations.csv").open() as f:
        names = sorted(r["program"] for r in csv.DictReader(f)
                       if r["build"] == "o1"
                       and r["program"] not in ("coremark", "dhrystone", "rv32i_bench"))
    if len(names) != 19 or len(set(names)) != 19:
        raise ValueError(names)
    return names


def scan(model, source, out):
    writer = csv.DictWriter(out, fieldnames=["isa", "name", "image", "trace", *FIELDS],
                            lineterminator="\n")
    writer.writeheader()
    with tempfile.TemporaryDirectory() as d:
        code, binary = Path(d) / "words", Path(d) / "flat"
        for isa in ("rv32i", "rv32i_zmmul"):
            for name in programs():
                root = source / isa / name
                elf, stream = root / "code.elf", root / "rtl.raw"
                image.extract(str(elf), code, zmmul=isa == "rv32i_zmmul")
                subprocess.run(["llvm-objcopy-21", "-O", "binary", elf, binary], check=True)
                data = subprocess.check_output([model, code, stream], text=True)
                counts = dict(kv.split("=") for kv in data.split())
                writer.writerow(dict(isa=isa, name=name, image=sha(binary), trace=sha(stream),
                                     **{k: int(counts[k]) for k in FIELDS}))
                out.flush()


if __name__ == "__main__":
    scan(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), sys.stdout)
