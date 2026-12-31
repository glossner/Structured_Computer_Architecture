"""Compare the branch, recovery, capacity and multi-block repeats without counting controls twice."""
import argparse
from decimal import Decimal as D
import json
from pathlib import Path
import re

from replay_clocks import assemble
from replay_products import check, digest, sha

BASE = Path(__file__).resolve().parent
STUDIES = {
    "targets": ("btb", "btbif", "ras", "stack", "ahead"),
    "repair": ("checkpoint", "prefix"),
    "throughput": ("ahead", "relay", "tag", "credit64", "credit"),
    "names": ("credit64", "credit", "names72", "names76"),
    "blocks": ("tandem", "scout", "coupled"),
}
CORES = tuple(dict.fromkeys(c for names in STUDIES.values() for c in names))
BUILDS = {"o1": 22, "o3": 21}
TIMES = ("first_r2r", "first_all", "repeat_r2r", "repeat_all")
# Rederive IPC and time from integer counters and each map. The first-edition
# speedup, miss rate and rounded display columns are not hardware observations.
DISPLAY = {"period_ps", "mhz", "ipc", "ms", "time_us", "speedup", "mpki"}
PREVIEW = {"peekable", "storeClear", "offers", "previews", "rereads", "lead"}


def index(items, program="program"):
    runs = {}
    for r in items:
        key = r["build"], r[program]
        check(key not in runs and key[0] in BUILDS, key)
        runs[key] = r
    for build, count in BUILDS.items():
        check(sum(b == build for b, name in runs) == count, build)
    return runs


def read_reference(base, read):
    oracle = index(r for r in read(base / "ilp/observations.csv") if r["build"] in BUILDS)
    flow = index(r for r in read(base / "targets/baseline.csv") if r["build"] in BUILDS)
    check(oracle.keys() == flow.keys(), "control flow images")
    joined = {c: {} for c in CORES}
    for study, cores in STUDIES.items():
        rows = read(base / study / "suite.csv")
        for c in cores:
            table = index((r for r in rows if r["core"] == c), "name")
            check(oracle.keys() == table.keys(), (c, study))
            for k, r in table.items():
                row = joined[c].setdefault(k, {})
                for f in r.keys() - DISPLAY:
                    check(row.setdefault(f, r[f]) == r[f], ("shared control", c, k, f))
    for c, table in joined.items():
        for k, row in table.items():
            o = oracle[k]
            for key, ref in [("trace", "trace_sha256"), ("image_sha256", "image_sha256"),
                             ("result", "expected"), ("retired", "retired")]:
                check(row[key] == o[ref], (c, k, key))
            groups = [int(row[f"group{i}"]) for i in range(5)]
            check(sum(groups) == int(row["cycles"]) and
                  sum(i * count for i, count in enumerate(groups)) == int(row["retired"]),
                  ("retirement", c, k))
    return joined, oracle, flow


def project(core, k, r, oracle, flow, ahead):
    _, n = k
    check((r["build"], r["program"]) == k and r["taken"] == int(oracle["taken"]) and
          r["branches"] == int(flow["conditional"]), ("profile", core, k))
    out = dict(r, core=core, name=n, trace=r["trace_sha256"],
               conditional=r["branches"], jal=flow["jal"])
    if core in ("btb", "btbif"):
        for f in ("rasHit", "rasWrong"):
            out.setdefault(f, 0)
    if core in STUDIES["repair"]:
        sizes = [r[f"controlIssue{i}"] for i in range(5)]
        canceled = r["repairs"] - r["repairedMisses"]
        check(canceled >= 0 and sum(sizes) == r["cycles"] and
              r["redirects"] == r["repairs"] + r["late"] == r["retiredMisses"] + canceled and
              r["recoveries"] == r["retiredMisses"] == r["branchMiss"] + r["jalrMiss"],
              ("repair", k))
        saved = int(ahead["cycles"]) - r["cycles"]
        gap = int(ahead["recoveryBubbles"]) - r["recoveryBubbles"]
        out.update(canceled=canceled, controlGrants=sum(i * v for i, v in enumerate(sizes)),
                   saved=saved, gap_saved=gap, other_saved=saved - gap)
    if core == "tandem":
        for f in PREVIEW:
            check(not r.get(f, 0), (core, k, f))
            out[f] = ""
    return out


def observe(root, core, joined, oracle, flow):
    directory = root / core
    runs = joined[core]
    keys = {b + "-" + n for b, n in runs}
    check(keys == {p.stem for p in directory.glob("*.json")} ==
          {p.stem for p in (directory / "raw").glob("*.log")}, ("run list", core))
    binaries, measurements, logs = set(), {}, {}
    for k, row in runs.items():
        stem = "-".join(k)
        rec = json.loads((directory / (stem + ".json")).read_bytes())
        binaries.add(rec["executable"])
        log = directory / "raw" / (stem + ".log")
        logs[stem] = sha(log)
        r = rec["measurement"]
        counters = [pair.split("=") for pair in log.read_text().split()]
        stats = {name: int(count) for name, count in counters}
        identity = {"build", "program", "image_sha256", "trace_sha256"}
        check(logs[stem] == rec["log"] and len(counters) == len(stats) and
              stats.keys() == r.keys() - identity and all(v == r[f] for f, v in stats.items()),
              ("raw counters", core, k))
        out = project(core, k, r, oracle[k], flow[k], joined["ahead"][k])
        for f, v in row.items():
            check(str(out[f]) == v, (core, k, f))
        measurements[stem] = r
    check(len(binaries) == 1, ("mixed simulators", core))
    return dict(executable=binaries.pop(), logs=digest(logs),
                measurements=digest(measurements), fields=fingerprint(runs))


def fingerprint(runs):
    return digest({"-".join(k): v for k, v in runs.items()})


def audit(joined, book):
    check(joined.keys() == book.keys() == set(CORES), "incomplete branch comparison")
    for c, runs in joined.items():
        record = book[c]
        check(set(record) == {"executable", "logs", "measurements", "fields"} and
              all(re.fullmatch("[0-9a-f]{64}", s) for s in record.values()) and
              fingerprint(runs) == record["fields"], c)
    for a, b, label in (("btb", "btbif", "BTB"), ("relay", "tag", "bypass"),
                        ("checkpoint", "prefix", "repair")):
        check(all(book[a][f] == book[b][f] for f in ("measurements", "logs")), label + " parity")


def times(joined, maps, csv_text):
    runs, totals = [], []
    for c in CORES:
        def estimate(build, name, retired, cycles):
            row = dict(core=c, build=build, program=name, retired=retired, cycles=cycles,
                       ipc=f"{D(retired)/cycles:.9f}")
            for kind in TIMES:
                row[kind + "_us"] = maps[c][kind + "_ps"] * cycles / 10**6
            return row

        for build, size in BUILDS.items():
            group = []
            for (b, n), r in sorted(joined[c].items()):
                if b == build:
                    group.append(estimate(build, n, int(r["retired"]), int(r["cycles"])))
            check(len(group) == size, (c, build))
            runs.extend(group)
            totals.append(estimate(build, "all" + str(size), sum(r["retired"] for r in group),
                                   sum(r["cycles"] for r in group)))
    return {"branch_programs.csv": csv_text(runs), "branch_totals.csv": csv_text(totals)}


def render(base, read, csv_text):
    joined, _, _ = read_reference(base, read)
    audit(joined, json.loads((base / "replay/branch_checks.json").read_bytes()))
    return times(joined, assemble(base, read), csv_text)


def capture(root, core, simulator, images, oracle):
    from retirement import measure

    check(core in CORES, core)
    out = root / core
    raw = out / "raw"
    out.mkdir(parents=True, exist_ok=False)
    raw.mkdir()
    args = argparse.Namespace(sim=simulator.resolve(), images=images, out=raw, probe_o1=False)
    binary = sha(simulator)
    for k, ref in oracle.items():
        stem = "-".join(k)
        check(sha(simulator) == binary, core)
        r = measure(ref, args)
        check(sha(simulator) == binary, core)
        proof = dict(executable=binary, measurement=r, log=sha(raw / (stem + ".log")))
        with (out / (stem + ".json")).open("x") as f:
            json.dump(proof, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    from replay_tables import rows

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    act = cli.add_mutually_exclusive_group()
    act.add_argument("--save", type=Path)
    act.add_argument("--capture", nargs=3, metavar=("CORE", "SIM", "IMAGES"))
    args = cli.parse_args()
    tables, refs, profiles = read_reference(BASE, rows)
    if args.capture:
        core, exe, images = args.capture
        capture(args.root, core, Path(exe), Path(images), refs)
        observe(args.root, core, tables, refs, profiles)
        print(core, "matched", len(refs), "programs")
        raise SystemExit
    proof = {c: observe(args.root, c, tables, refs, profiles) for c in CORES}
    audit(tables, proof)
    if args.save:
        with args.save.open("x") as f:
            json.dump(proof, f, indent=2, sort_keys=True)
            f.write("\n")
    else:
        check(proof == json.loads((BASE / "replay/branch_checks.json").read_bytes()), "raw hashes")
    print(len(proof), "implementations,", sum(map(len, tables.values())), "programs checked")
