"""Collect after successful ILP, FIR and short CoreMark runs, keeping different regions separate."""
import argparse
import csv
from hashlib import file_digest
import json
from pathlib import Path


def require(ok, label):
    if not ok:
        raise ValueError(label)


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def sha(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def stats(path):
    return dict(token.split("=") for token in path.read_text().split())


def check(path, row, cycles, expected):
    data = stats(path)
    require(data["cycles"] == cycles and data["retired"] == row["retired"]
            and data["result"] == expected, path)
    return data


def observe(folder, row, sanity=False):
    image = folder / "code.bin"
    raw = folder / "retire.raw"
    require(sha(image) == row["image_sha256"] and sha(raw) == row["trace_sha256"] and
            raw.stat().st_size == 28 * int(row["retired"]), folder)
    if row.get("build") == "o3":
        require(sha(folder / "threshold/code.bin") == row["image_sha256"], "O3 trial")
    expected = row.get("expected", "1")
    cycles = str(int(row["addi"]) + 6) if sanity else row["issue1_cycles"]
    one = check(folder / "issue1.log", row, cycles, expected)
    probe = check(folder / "probe.log", row, row["cycles"], expected)
    counts = stats(folder / "probe.txt")
    counts.update(probe)
    if sanity:
        fields = ["issued", "group0", "group4"]
        require(counts["idle1"] == row["discard"], "Discard cycles")
        build, name = "addi", row["addi"]
    else:
        fields = list(row)[list(row).index("retired"):list(row).index("dalu")]
        require(len(fields) == 75, "D7 fields")
        build, name = row["build"], row["program"]
    require(all(counts[k] == row[k] for k in fields), folder)
    return dict(build=build, program=name, retired=probe["retired"], issue1=one["cycles"],
                drain=probe["cycles"], image=row["image_sha256"], trace=row["trace_sha256"],
                one_log=sha(folder / "issue1.log"), d7_log=sha(folder / "probe.log"),
                counters=sha(folder / "probe.txt"))


def collect(base, work, short):
    ilp = base / "ilp"
    points = [observe(work / r["build"] / r["program"], r)
              for r in read(ilp / "observations.csv")]
    probes = [observe(work / ("addi" + r["addi"]), r, True)
              for r in read(ilp / "sanity.csv")]
    require(len(points) == 64 and len(probes) == 2, "D7 case count")
    require(sha(work / "dsp/fir.csv") == sha(base / "d7audit/fir.csv"), "FIR results")
    require(sha(short / "coremark.csv") == sha(ilp / "coremark.csv"), "Short CoreMark")
    runs = []
    for r in read(short / "coremark.csv"):
        folder = short / (r["core"] + "-" + r["build"])
        data = check(folder / "rtl.log", r, r["cycles"], "1")
        require(sha(folder / "code.bin") == r["image"] and
                sha(folder / "rtl.raw") == r["trace"], folder)
        require(all(data[k] == r[k] for k in
                    ("branches", "jumps", "loads", "stores", "redirects", "robFull")), folder)
        runs.append(dict(core=r["core"], build=r["build"], retired=data["retired"],
                         cycles=data["cycles"], image=r["image"], trace=r["trace"],
                         rtl=sha(folder / "rtl.log"), spike=sha(folder / "reference.log")))
    return dict(points=points, probes=probes, short=runs,
                fir=sha(work / "dsp/fir.csv"), crc=sha(short / "coremark.csv"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path, help="input and probe tree from ilp/replay.py")
    cli.add_argument("short", type=Path, help="separate tree from ilp/coremark.py")
    cli.add_argument("output", type=Path)
    cli.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = cli.parse_args()
    record = collect(args.root, args.work, args.short)
    with args.output.open("x") as out:
        json.dump(record, out, indent=2)
        out.write("\n")
    print(len(record["points"]), len(record["probes"]), len(record["short"]))
