"""Collect public-safe counters and path data from verified simulations and maps."""
import argparse
import csv
from hashlib import sha256
from itertools import islice
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASES = ("ahead", "simul1", "simul2", "simul4")
NEW = ("credit64", "credit", "relay", "tag", "solo1", "solo2", "solo4")


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def samples(work):
    """First 28 clocks of the traces underlying the three classroom examples."""
    for key, core, active, kind in (
            ("cores", "retimed", 0, "independent"), ("credit", "credit", 0, "independent"),
            ("smt", "simul2", 1, "independent"), ("smt", "simul2", 2, "independent"),
            ("solo", "solo2", 1, "independent"), ("solo", "solo2", 2, "independent"),
            ("cores", "ahead", 0, "dependent"), ("cores", "relay", 0, "dependent"),
            ("cores", "tag", 0, "dependent")):
        n = 64 if kind == "dependent" else 32768
        log = work / ("checked-" + key) / core / f"{active}-{kind}-{n}-0" / "cycles.txt"
        with log.open() as f:
            next(f)
            for line in islice(f, 28):
                if active:
                    edge, lanes, who, _, pcs, _ = line.split()
                    issue, retire = lanes.count(":"), pcs.count(",")
                    rows = rob = prf = ""
                else:
                    edge, issue, retire, _, _, rows, _, rob, prf, _, _ = line.split()
                    who = ""
                yield dict(core=core, active=active or 1, kind=kind, cycle=edge, grants=issue,
                           commits=retire, owner=who if int(retire) else "", rows=rows,
                           blocked_rob=rob, blocked_prf=prf)


def active_harts(work, cadence):
    """Check each hart's grants, ordered PCs and last edge before reducing to histograms."""
    for run in cadence:
        core = run["core"]
        if not core.startswith(("simul", "solo")) or (run["kind"], run["count"]) != ("independent", "32768"):
            continue
        n = int(run["active"])
        folder = work / ("checked-smt" if core.startswith("simul") else "checked-solo")
        folder = folder / core / f"{n}-independent-32768-0"
        _, *stats = [dict(s.split("=") for s in r.split()) for r in (folder / "stats.txt").read_text().splitlines()]
        histograms = [[[0] * 5, [0] * 5] for _ in stats]
        done, finish = [0] * n, [0] * n
        with (folder / "cycles.txt").open() as f:
            next(f)
            for cycle, line in enumerate(f, 1):
                edge, grants, who, _, pcs, _ = line.split()
                if int(edge) != cycle:
                    raise ValueError("Missing SMT cycle")
                issue = [0] * n
                for grant in grants.split(","):
                    if grant != "-":
                        issue[int(grant.split(":")[0])] += 1
                slots = [] if pcs == "-" else pcs.rstrip(",").split(",")
                if slots:
                    h = int(who)
                    for pc in slots:
                        if int(pc, 16) != 0x80000000 + 4 * done[h]:
                            raise ValueError("Dropped or misattributed SMT retirement")
                        done[h] += 1
                    finish[h] = cycle
                for h, (sent, retired) in enumerate(histograms):
                    sent[issue[h]] += 1
                    retired[len(slots) if int(who) == h else 0] += 1
        for h, (sent, retired) in enumerate(histograms):
            r = stats[h]
            if not (int(r["cycles"]) == finish[h] and int(r["hart"]) == h and
                    int(r["retired"]) == done[h] == 32771 and r["trace"] == run["trace_sha256"] and
                    sum(i * c for i, c in enumerate(sent)) == int(r["issued"])):
                raise ValueError("Inconsistent hart result")
            yield dict(core=core, active=n, hart=h, last_edge=finish[h],
                       **{k: r[k] for k in ("issued", "retired", "denied", "fetchWait", "commitWait", "trace")},
                       **{f"grant{i}": c for i, c in enumerate(sent)},
                       **{f"commit{i}": c for i, c in enumerate(retired)})


def lost_slots(work, cadence):
    """Classify each missing grant by the RTL's first reported block code."""
    for r in cadence:
        k = r["core"]
        if k.startswith(("simul", "solo")):
            continue
        folder = work / ("checked-" + {"credit": "credit", "early": "policies",
                                      "unified": "policies"}.get(k, "cores")) / k
        folder = folder / ("0-" + "-".join(r[s] for s in ("kind", "count", "waits")))
        clocks, idle = [0]*10, [0]*10
        observed = [0]*5
        width = int(r["width"])
        with (folder / "cycles.txt").open() as f:
            next(f)
            for edge, line in enumerate(f, 1):
                cycle, issued, _, block, *_ = line.split()
                if edge != int(cycle) or not 0 <= int(issued) <= width or not 0 <= int(block) < 10:
                    raise ValueError("Malformed grant or block")
                clocks[int(block)] += 1
                idle[int(block)] += width - int(issued)
                observed[int(issued)] += 1
        if observed != [int(r[f"grant{i}"]) for i in range(5)]:
            raise ValueError("Opportunity counts changed")
        stats = dict(k.split("=") for k in (folder / "stats.txt").read_text().split())
        yield dict(core=k, kind=r["kind"], count=r["count"], waits=r["waits"],
                   retired=r["retired"], extra=int(r["issued"])-int(r["retired"]),
                   recoveries=stats.get("recoveries", ""), recovery_clocks=stats.get("recoveryBubbles", ""),
                   **{f"cycles{i}": c for i, c in enumerate(clocks)},
                   **{f"idle{i}": c for i, c in enumerate(idle)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("work", "mapped", "budgets", "code", "liberty", "lef", "out"):
        parser.add_argument("--" + k, required=True, type=Path)
    a = parser.parse_args()
    sys.path.insert(0, str(a.code / "physical_design/asap7"))
    import report
    from collect import check_timing
    area = report.areas(a.liberty, a.lef)
    timing, stages, cadence, suite, shared = [], [], [], [], []
    a.out.mkdir(parents=True, exist_ok=True)
    columns = ("cells flops um2 r2r r2r_from r2r_to overall overall_from overall_to "
               "inputs outputs through electrical hold").split()
    for name in BASES + NEW:
        folder = a.mapped / name
        rtl, net = check_timing(folder)
        result = report.row(folder, area, {})
        timing.append(dict(core=name, rtl_sha256=rtl, netlist_sha256=net,
                           **{k: result.get(k, "") for k in columns}))
        b = a.budgets / name
        if (b / "r2r.rpt").read_bytes() != (folder / "r2r.rpt").read_bytes():
            raise ValueError(f"Unconstrained register endpoints changed in {b}")
        stages.extend(dict(core=name, **row) for row in read(b / "budget.csv"))
    for key in ("cores", "policies", "credit", "smt", "solo"):
        cadence.extend(read(a.work / ("checked-" + key) / "cadence.csv"))
    for c in ("ahead", "credit64", "credit", "relay", "tag"):
        for r in read(a.work / c / "runs.csv"):
            suite.append(dict(core=c, build=r["build"], name=r["program"], result=r["result"],
                              image_sha256=r["image_sha256"], trace=r["trace_sha256"],
                              **{k: r[k] for k in ("retired cycles issued robFull redirects prfFull "
                                                   "contention memConflict recoveryBubbles "
                                                   "group0 group1 group2 group3 group4").split()}))
    for mode in ("simul", "solo"):
        folder = a.work / ("jobs-" + mode)
        for r in read(folder / (mode + "-single.csv")):
            if r["n"] != "1" or r["kind"] != "single" or r["cycles"] != r["makespan"]:
                raise ValueError("Single-active comparison includes concurrent work")
            # Port-level SMT totals do not expose per-hart PRF counters or
            # benchmark retirement histograms. Leave such fields empty.
            suite.append(dict(core=mode+"1", build=r["build"], name=r["program"],
                              **{k: r[k] for k in ("result image_sha256 trace retired cycles "
                                                   "issued robFull redirects").split()}))
        shared.extend(read(folder / (mode + "-shared.csv")))
    for table, rows in (("timing", timing), ("stages", stages), ("cadence", cadence),
                        ("suite", suite), ("shared", shared), ("edges", list(samples(a.work))),
                        ("harts", list(active_harts(a.work, cadence))),
                        ("loss", list(lost_slots(a.work, cadence)))):
        write(a.out / (table + ".csv"), rows)
        print(table, len(rows), sha256((a.out / (table + ".csv")).read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
