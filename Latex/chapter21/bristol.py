"""Recompute the single-thread-per-core panel from the Bristol v1.0.2 ZIP.

Read data without extracting the archive or executing any of its scripts.
"""
import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
DIGEST = "500b1380e61289c30486d635221d7fbad690ed6d161fbae86dc9bc1275d9fa8f"
MACHINES = {"vera": 88, "turin-9r45": 96, "gnr": 96}
NAMES = {"nas_" + k + "_D": "NAS " + k.upper()
         for k in ("bt", "cg", "ep", "ft", "is", "lu", "mg", "sp", "ua")}
NAMES.update(cloverleaf="CloverLeaf", tealeaf="TeaLeaf", neutral="Neutral",
             minibude="miniBUDE", stream_gcc15="STREAM")
METRIC = dict(cloverleaf="wall_clock_s", minibude="sum_ms", neutral="wallclock_s",
              tealeaf="wallclock_s", stream_gcc15="triad_mb_s")


def require(ok, name):
    if not ok:
        raise ValueError(name)


def load(f):
    path = Path(f)
    require(sha256(path.read_bytes()).hexdigest() == DIGEST, "unexpected source ZIP")
    with ZipFile(path) as z:
        require(z.comment == b"f77c2ea7ed6a0014907ef48e1b404c799cef831d", "commit")
        for cpu, cores in MACHINES.items():
            base = "pmbs26-vera-artifact-1.0.2/"
            cmd = z.read(f"{base}benchmarks/perf/{cpu}/run_perf_stats.sh")
            pflag = 32 if cpu == "gnr" else 256
            require(f"-i 10 -p {pflag} --deck".encode() in cmd, cpu)
            values = {}
            for file, key in [("events", "event"), ("app-metrics", "metric")]:
                data = z.read(f"{base}results/perf/{cpu}/{file}.csv").decode()
                for row in csv.DictReader(StringIO(data)):
                    require(int(row["cores"]) == int(row["threads"]) == cores, row)
                    k = (row["app"], row[key])
                    # perf exports three rows named seconds. Times here come only
                    # from each application-specific field in app-metrics.csv.
                    if file == "events" and k[1] not in ("cycles", "instructions"):
                        continue
                    require(k not in values, k)
                    values[k] = row["value"]
            apps = sorted(a for a, k in values if k == "instructions")
            for a in apps:
                i, c = (int(values[a, k]) for k in ("instructions", "cycles"))
                metric = METRIC.get(a, "runtime_s")
                yield dict(cpu=cpu, app=a, cores=cores, instructions=i, cycles=c,
                           ipc=f"{i/c:.8f}", metric=metric, value=values[a, metric])


def render(rows):
    by = {}
    for r in rows:
        key = r["cpu"], r["app"]
        require(key not in by and r["cpu"] in MACHINES, key)
        require(int(r["cores"]) == MACHINES[r["cpu"]], r)
        require(int(r["instructions"]) > 0 and int(r["cycles"]) > 0, r)
        require(f'{int(r["instructions"])/int(r["cycles"]):.8f}' == r["ipc"], r)
        require(r["metric"] == METRIC.get(r["app"], "runtime_s") and float(r["value"]) > 0, r)
        by[key] = r
    require(set(by) == {(c, a) for c in MACHINES for a in NAMES}, "workload set")
    result = []
    for a, label in NAMES.items():
        group = [by[c, a] for c in MACHINES]
        ipc = [f'{float(r["ipc"]):.3f}' for r in group]
        scale = 1000 if a == "stream_gcc15" else 1
        stats = [f'{float(r["value"])/scale:,.2f}' for r in group]
        result.append(" & ".join([label, *ipc, *stats]) + r" \\")
    return "\n".join(result) + "\n"


def main():
    csvfile = ROOT / "sockets.csv"
    panel = ROOT / "sockets.tex"
    if len(sys.argv) > 1:
        rows = list(load(sys.argv[1]))
        selected = [r for r in rows if r["app"] in NAMES]
        require(len(rows) == 60, "unexpected archive contents")
        buf = StringIO()
        w = csv.DictWriter(buf, fieldnames=selected[0], lineterminator="\n")
        w.writeheader()
        w.writerows(selected)
        if sys.argv[2:] == ["--write"]:
            csvfile.write_text(buf.getvalue())
            panel.write_text(render(selected))
        require(csvfile.read_text() == buf.getvalue(), "changed measurements")
    rows = list(csv.DictReader(csvfile.open()))
    require(render(rows) == panel.read_text(), "stale table")
    print("Bristol counters verified for", len(rows), "platform and workload pairs")


if __name__ == "__main__":
    main()
