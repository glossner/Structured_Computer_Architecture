"""Check fresh Terrace evidence without distributing test binaries or raw traces."""
import argparse
import csv
import hashlib
from pathlib import Path

ORIGINAL = Path(__file__).resolve().parents[1] / "terrace"
SIGNATURES = "bf27ab67dd2a99f83d5e12cbaecd65712463e82bc8e2eb2dec6afc7a5aeec952"


def require(condition, where):
    if not condition:
        raise ValueError(f"Terrace evidence mismatch at {where}")


def signature_bank(folder):
    """Hash raw target bytes, in sorted relative filename order."""
    entries = (folder / "gate.tsv").read_text().splitlines()
    require(len(set(entries)) == len(entries) == 318, folder)
    cases = set()
    for entry in entries:
        name, delay, verdict = entry.split("\t")
        require(verdict == "PASS", entry)
        cases.add((name, delay))
    names = {name for name, _ in cases}
    require(len(names) == 159 and cases == {
        (name, delay) for name in names for delay in ("0", "5")
    }, folder)
    files = sorted(folder.rglob("*.sig"))
    expected = {f"{name}.{delay}.sig" for name, delay in cases}
    require(len(files) == 318 and {p.name for p in files} == expected, folder)
    digest = hashlib.sha256()
    for path in files:
        raw = path.read_bytes()
        require(raw, path)
        digest.update(raw)
    require(digest.hexdigest() == SIGNATURES, folder)


def boot(first, repeat):
    """Only the host executable has a new build identity."""
    rows = []
    for path in (first, repeat):
        with path.open() as f:
            row, = csv.DictReader(f)
        require(len(row) == 45 and len(bytes.fromhex(row.pop("sim"))) == 32, path)
        rows.append(row)
    require(rows[0] == rows[1], repeat)
    return rows[1]


def check(root, measured_boot):
    for log in ("test4/dir", "test8/dir", "testpair/scalar"):
        signature_bank(root / log)
    for name in ("stride", "walk", "probes", "streams", "chase"):
        f = name + ".csv"
        require((ORIGINAL / f).read_bytes() == (root / f).read_bytes(), f)
    measured = boot(ORIGINAL / "boot.csv", measured_boot)
    print("Three sets of 318 signatures, 165 cache observations,",
          len(measured), "boot fields and", measured["cycles"], "clocks")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, help="test directories and five recollected tables")
    cli.add_argument("boot", type=Path, help="boot.csv from the new system run")
    args = cli.parse_args()
    check(args.root, args.boot)
