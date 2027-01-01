"""Match same-lane cancellations with the preceding edge of the two-chain probe."""
import argparse
from collections import defaultdict
import csv
from hashlib import sha256
from pathlib import Path

BASE = Path(__file__).resolve().parent
CHAIN = range(0x80000020, 0x80000040, 4)
EXAMPLE = 0x80000028


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_attempts(events):
    attempts, canceled = defaultdict(list), set()
    previous = {}
    for cycle, row in enumerate(events, 1):
        mask = int(row["retry_previous"])
        require(int(row["cycle"]) == cycle and 0 <= mask < 16, "cycle or mask")
        for lane in range(4):
            if mask & (1 << lane):
                require(lane in previous, "veto on empty lane")
                canceled.add((cycle - 1, lane))
        fields = row["issue_pcs"].split(",")
        require(len(fields) == 4, "issue width")
        previous = {i: int(pc, 16) for i, pc in enumerate(fields) if pc != "-"}
        for lane, pc in previous.items():
            if pc in CHAIN:
                attempts[pc].append((cycle, lane))
    return attempts, canceled


def measure(prefix):
    with prefix.with_suffix(".exec").open() as events:
        attempts, canceled = read_attempts(csv.DictReader(events, delimiter=" "))
    with prefix.with_suffix(".trace").open() as trace:
        rows = list(csv.DictReader(trace, delimiter=" "))
    require(len(rows) == 58, "retirement count")
    grants, retires = {}, {}
    for pc in CHAIN:
        live = [t for t in attempts[pc] if t not in canceled]
        retired = [int(r["cycle"]) for r in rows if int(r["pc"], 16) == pc]
        require(len(live) == len(retired) == 1 and live[0][0] < retired[0], hex(pc))
        grants[pc], retires[pc] = live[0], retired[0]
    body = "".join(" ".join(r[k] for k in ("pc", "inst", "rd", "data")) + "\n" for r in rows)
    return dict(attempts=sum(map(len, attempts.values())), grants=len(grants),
                first=attempts[EXAMPLE][0][0], lane=attempts[EXAMPLE][0][1],
                survives=grants[EXAMPLE][0], retired_at=retires[EXAMPLE],
                stream=sha256(body.encode()).hexdigest(),
                events=sha256(prefix.with_suffix(".exec").read_bytes()).hexdigest())


def check(root, exact=False):
    with (BASE / "replay/load_retry.csv").open() as src:
        records = list(csv.DictReader(src))
    keys = {(r["processor"], r["wait"], r["ordered"]) for r in records}
    require(len(records) == 18 and keys == {
        (k, w, m) for k in ("jet64", "sprint64", "trim64")
        for w in ("0", "6", "19") for m in ("0", "1")}, "probe coverage")
    for row in records:
        folder = root / row["processor"]
        prefix = folder / ("wait" + row["wait"] + ".ordered" + row["ordered"] + ".exec")
        # GCC can vary a temporary object name in the ELF string table.
        # Compare signatures, execution events and architectural retirements.
        if exact:
            require(sha256((folder / "probe.elf").read_bytes()).hexdigest() == row["elf"], "ELF")
        sig = prefix.with_suffix(".sig").read_bytes()
        require(sha256(sig).hexdigest() == row["signature"], "signature")
        for key, value in measure(prefix).items():
            require(str(value) == row[key], f"{prefix} {key}")
    return len(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="parent of jet64, sprint64 and trim64")
    parser.add_argument("--exact", action="store_true", help="also check archived ELF bytes")
    args = parser.parse_args()
    print(check(args.root, args.exact), "retry runs matched")
