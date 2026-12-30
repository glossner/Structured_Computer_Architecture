"""Check the GU100 intervals on both maps, from Rapid through Quay64."""
import argparse
from collections import Counter
import csv
from decimal import Decimal as D
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re

from replay_clocks import assemble

BASE = Path(__file__).resolve().parent
GROUPS = dict(lsu=15, ports=18, carry64=2, stride64=16, rejoin64=16, supply64=4,
              packed64=24, retime64=8)
SEEDS = {"gzu": (27853338, 0x988c), "gzu-validation": (27880413, 0x844d)}
DISPLAY = ("Ptag Plink Pulse64 Spark64 Pivot64 Flight64 Turn64 Span64 "
           "Arc64 Bay64 Cove64 Quay64").split()
OPTIONAL = "earlyUsed earlyWrong parked offers2 served2 simultaneous duringWait".split()
UNMAPPED = {"braid64", "knot64"}


def check(p, label):
    if not p:
        raise ValueError(label)


def hash_file(p):
    with p.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def fingerprint(row):
    return sha256(json.dumps(row, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def cases(base, read):
    result = {}
    refs = {r["key"]: r for r in read(base / "coremark/references.csv")}
    control = {r["key"]: r for r in read(base / "coremark/observed.csv")}
    for group, count in GROUPS.items():
        old = read(base / group / "observed.csv")
        check(len(old) == count, group)
        for r in old:
            key = r["key"]
            name = r["core"] + "/" + key
            check(name not in result, name)
            ref = refs[key]
            baseline = control[key]
            check(r["image"] == ref["image"] == baseline["image"] and
                  r["trace"] == baseline["trace"], f"{name} program")
            check((int(r["retired"]), int(ref["crcfinal"])) == SEEDS[key], name)
            for field in ("begin", "end"):
                check(r[field] == ref[field] == baseline[field], f"{name} marker")
            verify(r)
            result[name] = (group, r, ref)
    check(Counter(r["key"] for _, r, _ in result.values()) == {"gzu": 53, "gzu-validation": 50},
          "GU coverage")
    check({name[:-4] for name in result if name.endswith("/gzu") and
           name + "-validation" not in result} == {"rapid", "swift", "paced"}, "pilot controls")
    return result


def verify(row):
    def counter(field):
        return int(row[field])

    n, clocks = counter("retired"), counter("cycles")
    check(n == counter("end") - counter("begin"), "retirement interval")
    check(clocks == counter("last") - counter("first") + 1 and
          0 <= counter("first") <= counter("last") <= counter("total"), "clock interval")
    for stem, expected in (("issue", counter("grants")), ("retire", n)):
        hist = [counter(f"{stem}{i}") for i in range(5)]
        check(min(hist) >= 0 and sum(hist) == clocks and
              sum(i * value for i, value in enumerate(hist)) == expected, stem)
    check(counter("retire0") == sum(counter(f"idle{i}") for i in range(6)), "idle clocks")
    check(counter("issue0") == counter("none") + counter("noPending"), "grant clocks")


def collect(folder, group, row, ref):
    """Reconstruct the published columns from a completed streamed Spike comparison."""
    from carry64.collect import counts
    name = row["core"]
    timer = counts(folder / "meter")
    log = counts(folder / "rtl.log")
    record = json.loads((folder / "verified.json").read_bytes())
    check(log["result"] == 1 and log["retired"] == int(ref["retired"]) and
          log["cycles"] == record["total"], f"{name} whole")
    check(timer and all(record[f] == v for f, v in timer.items()), f"{name} meter")
    for field in record:
        if field.startswith("ram"):
            check(log[field] == record[field], f"{name} {field}")
    if group == "packed64" and name != "span64":
        # See packed64/collect.py. Only Span has this logic in the initial packed set.
        check("linked" not in timer and "linked" not in record, name)
        record["linked"] = 0
    measured = {}
    for field in row:
        if field.startswith("whole_"):
            key = field[6:]
            value = log.get(key, "") if group == "ports" and key in OPTIONAL else log[key]
        else:
            value = record[field]
        measured[field] = str(value)
    check(measured == row, f"{name} observation")
    return dict(digest=fingerprint(measured), log=hash_file(folder / "rtl.log"),
                meter=hash_file(folder / "meter"), verified=hash_file(folder / "verified.json"))


def audit(source, receipts):
    check(receipts.keys() == source.keys(), "missing or extra GU run")
    for name, (_, r, _) in source.items():
        proof = receipts[name]
        check(proof["digest"] == fingerprint(r), f"{name} counters")
        check(proof.keys() == {"digest", "log", "meter", "verified", "driver"} and
              all(re.fullmatch(r"[a-f0-9]{64}", stamp) for stamp in proof.values()), name)
        check(proof["driver"] == receipts[r["core"] + "/gzu"]["driver"], "changed observer")


def render(base, read, csv_text):
    source = cases(base, read)
    audit(source, json.loads((base / "replay/gu_checks.json").read_bytes()))
    clocks = assemble(base, read)
    out = {}
    for name, (group, r, ref) in source.items():
        k = r["core"]
        cycles = int(r["cycles"])
        item = dict(group=group, core=k, seed=r["key"], image=r["image"], trace=r["trace"],
                    crcfinal=f'{int(ref["crcfinal"]):04x}', whole_retired=ref["retired"],
                    whole_cycles=r["total"], retired=r["retired"], cycles=cycles,
                    ipc=f'{D(r["retired"])/cycles:.9f}', zero_retired=r["retire0"],
                    four_retired=r["retire4"], redirects=r["redirects"])
        check((k not in clocks) == (k in UNMAPPED), f"{k} timing")
        for label in ("first_r2r", "first_all", "repeat_r2r", "repeat_all"):
            item[label + "_ms"] = "" if k in UNMAPPED else clocks[k][label + "_ps"] * cycles / 10**9
        out[name] = item
    panel = [r"\newcommand{\RepeatGURows}{%"]
    for label in DISPLAY:
        key = label.lower()
        a, b = (out[key + "/" + seed] for seed in SEEDS)
        period = clocks[key]["repeat_r2r_ps"]
        panel.append(f"{label} & {int(a['cycles']):,} & {D(a['ipc']):.3f} & {period:,.2f} & "
                     f"{a['first_r2r_ms']:.3f} & {a['repeat_r2r_ms']:.3f} & "
                     f"{b['repeat_r2r_ms']:.3f} " + r"\\")
    panel.append("}")
    return {"gu_intervals.csv": csv_text(list(out.values())), "gu_rows.tex": "\n".join(panel) + "\n"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()

    def read(path):
        with path.open(newline="") as f:
            return list(csv.DictReader(f))

    results = {}
    source = cases(BASE, read)
    for name, (group, row, ref) in source.items():
        folder = args.root / name
        results[name] = collect(folder, group, row, ref)
        driver, = (folder.parent / "driver.sha256").read_text().splitlines()
        results[name]["driver"] = driver.split("  ", 1)[0]
    audit(source, results)
    if args.save:
        with args.save.open("x") as f:
            json.dump(results, f, indent=2, sort_keys=True)
            f.write("\n")
    else:
        check(json.loads((BASE / "replay/gu_checks.json").read_bytes()) == results, "raw receipts")
    print(len(results), "verified GU intervals", sum(len(r) for _, r, _ in source.values()), "fields")
