"""Collect verified replay outputs. No provisional or interpolated rows."""
import argparse
import csv
import json
from pathlib import Path
import re

CPUS = "pstack pahead ptag plink pqueue ptwin pslice pburst pfinish".split()
DUAL = CPUS[5:]
CASES = ("gzu", "gzu-validation")
HERE = Path(__file__).resolve().parent
BATCH = """core opt name image trace result retired cycles loads stores issued redirects
    robFull prfFull contention memConflict forwarded group0 group1 group2 group3 group4
    ramEligible ramOlder ramDisjoint ramCover ramHit ramCommitted occupiedRows pending
    recoveryBubbles recoveries rasHit rasWrong jalrMiss branchMiss""".split()
EXTRA = "earlyUsed earlyWrong parked offers2 served2 simultaneous duringWait".split()


def rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def counts(path):
    return {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", path.read_text())}


def save(path, table):
    if not table or any(r.keys() != table[0].keys() for r in table):
        raise ValueError(f"empty or inconsistent measurement schema for {path}")
    with path.open("w") as stream:
        writer = csv.DictWriter(stream, list(table[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)


def load_trace(root):
    """First two groups at striped_begin in the published cumulative.S ELF."""
    filename = root / "probes/pfinish/cumulative.pfinish.0.exec"
    with filename.open() as src:
        records = list(csv.DictReader(src, delimiter=" "))
    clocks = {int(r["cycle"]):r for r in records}
    result = []
    for i in range(8):
        pc = f"{0x800004f0 + 4*i:08x}"
        grant, = [r for r in records if pc in r["issue_pcs"].split(",")]
        commit, = [r for r in records if pc in r["retire_pcs"].split(",")]
        lane = grant["issue_pcs"].split(",").index(pc)
        t = int(grant["cycle"])
        response = clocks[t+3]
        port = ("primary","secondary")[lane%2]
        if not int(response[port]) & 1:
            raise ValueError(f"missing physical response at {pc}")
        result.append(dict(pc=pc, bank=lane, grant=t, port=lane%2, response=t+3,
                           status=response[port], retire=commit["cycle"]))
    return result


def run(root, destination):
    images = rows(HERE.parent / "products/flow/flow.csv")
    hardware, observed, micro, fir, probes, responses = [], [], [], [], [], []
    for core in CPUS:
        for key in CASES:
            folder = root / "cm" / core / key
            r = json.loads((folder / "verified.json").read_text())
            if (r["core"], r["key"]) != (core,key):
                raise ValueError("misfiled GU result")
            raw = counts(folder / "rtl.log")
            if raw["result"] != 1 or raw["cycles"] != r["total"]:
                raise ValueError("bad GU whole-program result")
            # Keep setup and termination counters explicitly distinct.
            fields = "retired loads stores redirects recoveryBubbles rasHit rasWrong jalrMiss branchMiss".split()
            for k in ("ramEligible","ramOlder","ramDisjoint","ramCover","ramHit","ramCommitted"):
                if r.pop(k) != raw[k]:
                    raise ValueError("whole-image RAM counters differ from the log")
                fields.append(k)
            timed = counts(folder / "meter")
            if not timed or any(v != r[k] for k,v in timed.items()):
                raise ValueError("timer data differ from the meter")
            r.update({"whole_"+k:raw[k] for k in fields})
            r.update({"whole_"+k:raw.get(k,"") for k in EXTRA})
            observed.append(r)
        for image in images:
            opt, program = image["opt"], image["name"]
            folder = root / "suite" / core / opt / program
            r = json.loads((folder / "checked.json").read_text())
            if (r["core"], r["opt"], r["name"]) != (core,opt,program):
                raise ValueError("misfiled program")
            if any(r[k] != v for k, v in counts(folder / "rtl.log").items()):
                raise ValueError("checked record no longer agrees with RTL log")
            hardware.append({k:r[k] for k in BATCH} | {k:r.get(k,"") for k in EXTRA})
        micro += rows(root / "micro" / core / "micro.csv")
        fir += rows(root / "fir" / core / "fir.csv")
        probes += rows(root / "probes" / core / "cumulative.csv")
        if core in DUAL:
            for wait in (0,6,19):
                prefix = root / "probes" / core / f"cumulative.{core}.{wait}"
                log = counts(Path(str(prefix) + ".log"))
                with Path(str(prefix) + ".exec").open() as stream:
                    trace = list(csv.DictReader(stream, delimiter=" "))
                addr = sum(int(r["address_parts"]) for r in trace)
                data = sum(int(r["data_parts"]) for r in trace)
                same = sum(int(r["primary"]) & int(r["secondary"]) & 1 for r in trace)
                if same != log["simultaneous"]:
                    raise ValueError("inconsistent dual response counter")
                responses.append(dict(core=core, wait=wait, address_parts=addr, data_parts=data,
                    **{k:log[k] for k in ("retired","offers2","served2","simultaneous","duringWait")}))
    destination.mkdir(exist_ok=True, parents=True)
    for name, table in [("hardware",hardware), ("observed",observed), ("micro",micro),
                        ("fir",fir), ("probes",probes), ("responses",responses),
                        ("kernel",rows(root / "monitor/ports.csv")), ("trace",load_trace(root))]:
        save(destination / (name + ".csv"), table)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    run(args.root, args.destination)
