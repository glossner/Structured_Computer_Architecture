"""Recheck load/store results, port witnesses and timing on the same programs."""
import argparse
import csv
from decimal import Decimal as D
import json
from pathlib import Path
import re

from ports.collect import CPUS, DUAL, EXTRA, counts, load_trace
from replay_clocks import assemble
from replay_products import digest, sha

BASE = Path(__file__).resolve().parent
BEFORE = ("rapidb", "swiftb", "pacedb")
AFTER = ("rapids", "swifts", "paceds")
KEYS = BEFORE + AFTER + tuple(CPUS)
FINAL = {"ptag", "plink", "pqueue", "ptwin", "pslice", "pburst"}
NAMES = ("Rapid B", "Swift B", "Paced B", "Rapid", "Swift", "Paced")
PROBES = {"lsu": {"micro": 84, "fir": 12},
          "ports": {"micro": 108, "fir": 18, "probes": 108, "responses": 12,
                    "kernel": 14, "trace": 8}}


def require(predicate, why):
    if not predicate:
        raise ValueError(why)


def fingerprint(items):
    """Keep duplicates, disregard the order in which parallel jobs finished."""
    return digest(sorted([sorted((k, str(v)) for k, v in r.items()) for r in items]))


def read_reference(base, read):
    flow = {(r["opt"], r["name"]): r for r in read(base / "products/flow/flow.csv")
            if r["isa"] == "rv32i_zmmul"}
    require(len(flow) == 45, "control")
    programs, checks = {}, {}
    for family, files in PROBES.items():
        for name, size in files.items():
            table = read(base / family / (name + ".csv"))
            require(len(table) == size, name)
            checks[family + "/" + name] = table
        for r in read(base / family / "hardware.csv"):
            c, key = r["core"], (r["opt"], r["name"])
            require((c in CPUS) == (family == "ports"), family)
            control = flow[key]
            for field, other in [("image", "sha256"), ("trace", "trace_sha256"),
                                 ("retired", "retired"), ("result", "expected")]:
                require(r[field] == control[other], (c, key, field))
            require(key not in programs.setdefault(c, {}), (c, key))
            programs[c][key] = r
    require(programs.keys() == set(KEYS), "access implementations")
    for c, runs in programs.items():
        require(runs.keys() == flow.keys(), c)
    for a, b in zip(BEFORE, AFTER, strict=True):
        require(all(r["cycles"] == programs[b][key]["cycles"] for key, r in programs[a].items()),
                f"changed fallback {a}")
    for r in checks["lsu/fir"] + checks["ports/fir"]:
        ref = programs[r["core"]][r["opt"], "fir"]
        require(r["verified_outputs"] == "1024" and r["image"] == ref["image"] and
                r["trace"] == ref["trace"] and r["cycles"] == ref["cycles"] and
                int(r["kernel_end"]) - int(r["kernel_start_exclusive"]) == int(r["kernel_cycles"]),
                "filter")
    return programs, checks


def read(path, delimiter=","):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter=delimiter))


def observe(root, core, expected):
    directory = root / ("current-driver" if core in FINAL else "") / core
    records, stamps = [], {}
    for key, schema in expected.items():
        run = directory / "suite" / core / key[0] / key[1]
        r = json.loads((run / "checked.json").read_bytes())
        log = counts(run / "rtl.log")
        require(log and all(r[k] == v for k, v in log.items()), (core, key, "counters"))
        record = {k: str(r.get(k, "") if k in EXTRA else r[k]) for k in schema}
        require(record == schema, (core, key))
        records.append(record)
        stamps["/".join(key)] = [sha(run / f) for f in ("checked.json", "rtl.log")]
    return {"fields": fingerprint(records), "raw": digest(stamps)}


def witnesses(root):
    waits = read(root / "wait-tests/micro.csv")
    out = {"lsu/micro": [dict(r, core=r["core"] + ("" if r["core"] == "mulflow" else "b"))
                          for r in waits]}
    for core in KEYS:
        base = root / ("current-driver" if core in FINAL else "") / core
        family = "ports" if core in CPUS else "lsu"
        out.setdefault(family + "/fir", []).extend(read(base / "fir/fir.csv"))
        if core not in BEFORE:
            micro = read(base / "micro/micro.csv")
            expected = core if core in CPUS else core[:-1]
            require({r["core"] for r in micro} == {expected}, "mode")
            out.setdefault(family + "/micro", []).extend(dict(r, core=core) for r in micro)
        if core not in CPUS:
            continue
        probe = base / "probes" / core
        out.setdefault("ports/probes", []).extend(read(probe / "cumulative.csv"))
        if core not in ("pstack", "pahead"):
            out.setdefault("ports/kernel", []).extend(read(base / "fir/ports.csv"))
        if core in DUAL:
            for w in (0, 6, 19):
                prefix = probe / f"cumulative.{core}.{w}"
                log = counts(Path(str(prefix) + ".log"))
                samples = read(Path(str(prefix) + ".exec"), " ")
                both = sum(int(r["primary"]) & int(r["secondary"]) & 1 for r in samples)
                require(both == log["simultaneous"], (core, w))
                row = dict(core=core, wait=w, simultaneous=both)
                row.update({k: log[k] for k in ("retired", "offers2", "served2", "duringWait")})
                for k in ("address_parts", "data_parts"):
                    row[k] = sum(int(r[k]) for r in samples)
                out.setdefault("ports/responses", []).append(row)
        if core == "pfinish":
            out["ports/trace"] = load_trace(base)
    return {k: fingerprint(r) for k, r in out.items()}


def audit(source, checks, data):
    require(data.keys() == {"runs", "fixtures"} and data["runs"].keys() == source.keys(),
            "incomplete batches")
    for key, group in source.items():
        record = data["runs"][key]
        require(fingerprint(group.values()) == record["fields"] and
                re.fullmatch("[0-9a-f]{64}", record["raw"]), key)
    require(data["fixtures"] == {k: fingerprint(table) for k, table in checks.items()},
            "changed probe")


def render(base, reader, csv_text):
    source, checks = read_reference(base, reader)
    audit(source, checks, json.loads((base / "replay/access_checks.json").read_bytes()))
    clocks = assemble(base, reader)
    times, totals = [], []
    panel = [r"\newcommand{\RepeatAccessRows}{%"]
    for key, label in zip(KEYS, (*NAMES, *(n.capitalize() for n in CPUS)), strict=True):
        def timer(build, name, n, cycles):
            point = dict(core=key, build=build, program=name, retired=n, cycles=cycles,
                         ipc=f"{D(n)/cycles:.9f}")
            for kind in ("first_r2r", "first_all", "repeat_r2r", "repeat_all"):
                point[kind + "_us"] = clocks[key][kind + "_ps"] * cycles / 10**6
            return point

        line = [label, f"{clocks[key]['repeat_r2r_ps']:,.2f}"]
        for (opt, name), r in source[key].items():
            times.append(timer(opt, name, int(r["retired"]), int(r["cycles"])))
        for opt in ("o1", "o3"):
            group = [r for r in times if r["core"] == key and r["build"] == opt and r["program"] != "fir"]
            require(len(group) == 21, opt)
            value = timer(opt, "source21", sum(r["retired"] for r in group),
                          sum(r["cycles"] for r in group))
            totals.append(value)
            line += [f"{value[p + '_us']/1000:.3f}" for p in ("first_r2r", "repeat_r2r", "repeat_all")]
        if key in ("ptag", "plink", "pqueue", "ptwin", "pburst", "pfinish"):
            panel.append(" & ".join(line) + r"\\")
    panel.append("}")
    return {"access_programs.csv": csv_text(times), "access_totals.csv": csv_text(totals),
            "access_rows.tex": "\n".join(panel) + "\n"}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--save", type=Path)
    args = cli.parse_args()
    source, checks = read_reference(BASE, read)
    result = {"fixtures": witnesses(args.root),
              "runs": {key: observe(args.root, key, runs) for key, runs in source.items()}}
    audit(source, checks, result)
    if args.save:
        with args.save.open("x") as f:
            json.dump(result, f, indent=2, sort_keys=True)
            f.write("\n")
    else:
        require(json.loads((BASE / "replay/access_checks.json").read_bytes()) == result, "raw hashes")
    print(sum(len(x) for x in source.values()), "program records and",
          sum(len(x) for x in checks.values()), "fixture records checked")
