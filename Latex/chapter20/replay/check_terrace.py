"""Check fresh Terrace evidence without distributing test binaries or raw traces."""
import argparse
import csv
import hashlib
import json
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


def linux(rows, receipts):
    """Check all 50 portable fields, including image identity and timing boundaries."""
    measured = {(r["case"], r["policy"]): dict(r) for r in rows}
    expected = {(c, p) for c in ("gzu", "gzu-validation") for p in ("cached", "direct")}
    require(len(rows) == len(receipts) == 4 and set(measured) == expected, "Linux coverage")
    seen = set()
    for r in receipts:
        key = (r["case"], r["policy"])
        require(key in measured and key not in seen, "Linux duplicate or wrong case")
        seen.add(key)
        data = measured[key]
        require(len(bytes.fromhex(data.pop("sim"))) == 32 and len(data) == 50, "Linux fields")
        raw = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
        require(hashlib.sha256(raw).hexdigest() == r["fields_sha256"], "Linux observations")
        require(int(data["clocks"]) == int(data["last"]) - int(data["first"]) + 1,
                "Linux interval")
        begin, end = (int(data[k], 16) for k in ("start", "stop"))
        require(r["reference"] == f"user reference start=0x{begin:016x} stop=0x{end:016x} "
                f"timed={data['timed']}", "Spike user reference")
        line = " ".join(k + "=" + data[k] for k in ("seed", "list", "matrix", "state", "final"))
        message = f"COREMARK_CRC {line}\nCOREMARK_PASS\n".encode()
        require(hashlib.sha256(message).hexdigest() == r["crc_log"], "QEMU checksums")
    for field in ["simulator", "spike", "qemu", "uart", "harts"]:
        hashes = {r[field] for r in receipts}
        require(all(len(bytes.fromhex(x)) == 32 for x in hashes), field)
        require(len(hashes) == (4 if field in ("uart", "harts") else 1), field)
    return measured


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def bare(records, observations, root=None):
    """The two sampler generations differ at one edge after the final retirement."""
    fields = ("iLookup", "iHit", "dLookup", "dHit", "dAccept", "writes")

    def key(row):
        return row["width"], row["policy"], row["case"]

    expected = {(w, p, seed)
                for w, p in (("4", "cold"), ("4", "warm"), ("4", "hit3"),
                             ("8", "cold"), ("8", "warm"))
                for seed in ("gzu", "gzu-validation")}
    index = {key(row): row for row in observations}
    require(len(records) == len(observations) == 10 and
            {key(r) for r in records} == set(index) == expected, "bare coverage")
    for row in records:
        w, p, seed = key(row)
        proof = index[key(row)]
        require(proof["observer"] == "580fdf7446f491fddb43e4117d42081ca532bf67", "timer revision")
        body = json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
        require(len(row) == 59 and hashlib.sha256(body).hexdigest() == proof["observation"],
                "bare timer or collector")
        require(int(row["clocks"]) == int(row["last"]) - int(row["first"]) + 1
                and int(row["timed"]) == int(row["end"]) - int(row["begin"]), "bare limits")
        delta = (1, 1, 1, 1, 1, 1) if w == "4" else (2, 2, 0, 0, 0, 0)
        if p == "hit3":
            delta = (0,) * len(fields)
        require(tuple(int(proof[f]) for f in fields) == delta and
                proof["hart_label"] == ("" if p == "hit3" else "0") and
                (proof["first_log"] == proof["repeat_log"]) == (p == "hit3"),
                "post-stop probes")
        if root:
            path = root / f"c{w}-{p}" / seed
            for f, sha in (("roi.txt", proof["timer"]), ("rtl.log", proof["repeat_log"]),
                           ("code.elf", row["elf"])):
                require(hashlib.sha256((path / f).read_bytes()).hexdigest() == sha, f)
    if root:
        from runpy import run_path
        results = run_path(str(ORIGINAL / "collect.py"))["bare"](root)
        collected = [{k: str(v) for k, v in row.items()} for row in results]
        require(collected == records, "published cache observations")
    return index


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
    cli.add_argument("--linux", type=Path, help="recollected Linux CoreMark rows")
    cli.add_argument("--bare", type=Path, help="parent of the ten CoreMark runs")
    args = cli.parse_args()
    if args.bare:
        bare(read(ORIGINAL / "bare.csv"), read(Path(__file__).with_name("terrace_bare.csv")), args.bare)
    check(args.root, args.boot)
    if args.linux:
        cases = linux(read(args.linux), read(Path(__file__).with_name("terrace_linux.csv")))
        print(len(cases), "matching Linux user intervals")
