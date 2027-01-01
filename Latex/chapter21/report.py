"""Audit the paired RV64 receipts and regenerate the teaching tables."""
import argparse
import csv
import io
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
LABELS = {"ring-8": "Ring 8", "ring-256": "Ring 256",
          "bfs-256": "BFS 256", "bfs-2048": "BFS 2,048",
          "PR-256": "Rank 256", "PR-2048": "Rank 2,048",
          "SSSP-256": "Paths 256", "SSSP-2048": "Paths 2,048",
          "cg-128": "CG 128", "cg-1400": "CG 1,400"}
HASHES = ("sim", "elf", "reference", "events", "trace")
COUNTS = ("retired", "work", "startIndex", "stopIndex", "roiInt", "roiFp",
          "intLoad", "fpLoad")
IDLE = ("inactive", "prefix", "empty", "pending", "blocked", "load", "store",
        "branch", "other")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(raw):
    return [{k: v if k in (*HASHES, "name", "begin", "end") else int(v)
             for k, v in r.items()} for r in csv.DictReader(io.StringIO(raw))]


def validate(rows):
    expected = [(key, p) for key in LABELS for p in (0, 1)]
    require([(r["name"], r["policy"]) for r in rows] == expected, "pair order")
    require(len({r["sim"] for r in rows}) == 1, "different machines")
    pairs = list(zip(rows[::2], rows[1::2]))
    require(len({r["elf"] for r, _ in pairs}) == len(LABELS), "duplicate workload")
    for a, b in pairs:
        key = a["name"]
        for field in (*COUNTS, "sim", "elf", "begin", "end", "reference", "events"):
            require(a[field] == b[field], (key, field))
        for r in (a, b):
            require(all(re.fullmatch("[0-9a-f]{64}", r[k]) for k in HASHES), "digest")
            require(all(v >= 0 for v in r.values() if type(v) is int), "negative count")
            require(int(r["begin"], 16) != int(r["end"], 16), "kernel labels")
            require(r["stopIndex"] < r["retired"] and
                    r["stopIndex"] - r["startIndex"] == r["work"] > 0, "retire indices")
            require(r["last"] < r["cycles"] and
                    r["last"] - r["first"] + 1 == r["clocks"] > 0, "clocks")
            require(r["intLoad"] + r["fpLoad"] <= r["retired"] and
                    r["roiInt"] + r["roiFp"] <= r["work"] and
                    r["roiInt"] <= r["intLoad"] and r["roiFp"] <= r["fpLoad"], "load class")
            require(r["vp"] == r["okV"] + r["wrongV"] + r["discarded"], "offers")
            require(r["okV"] <= r["intLoad"] and r["wrongV"] <= r["replay"] and
                    r["consumers"] <= r["issue"], "coverage")
            require(r["early"] == r["hit"] + r["firstMiss"] and
                    r["issuedEarly"] <= r["early"], "first cache lookups")
            require(r["wrongDir"] <= r["conditional"], "branch count")
            for kind, total in (("issue", "issue"), ("retire", "retired")):
                bins = [r[kind + str(k)] for k in range(11)]
                require(sum(bins) == r["cycles"], kind)
                require(sum(i*c for i, c in enumerate(bins)) == r[total], total)
            require(r["prefix"] == 0 and sum(r[k] for k in IDLE) == r["retire0"], "idle")
        require(not a["vp"] and not a["consumers"], "disabled control")
        if b["trace"] == a["trace"]:
            require(a["first"] == b["first"] and a["last"] == b["last"], "timestamps")
    return pairs


def percent(n, d):
    return f"{100*n/d:.2f}" if d else "---"


def performance(a, b):
    return [LABELS[a["name"]], f'{a["work"]:,}', f'{a["clocks"]:,}', f'{b["clocks"]:,}',
            f'{a["work"]/a["clocks"]:.3f}', f'{b["work"]/b["clocks"]:.3f}',
            percent(b["clocks"] - a["clocks"], a["clocks"])]


def predictions(a, b):
    return [LABELS[a["name"]], *[f"{b[k]:,}" for k in
            ("vp", "okV", "wrongV", "discarded", "intLoad")],
            percent(b["okV"], b["okV"] + b["wrongV"]), percent(b["okV"], b["intLoad"])]


def whole(a, b):
    return [LABELS[a["name"]], f'{a["retired"]:,}', f'{a["cycles"]:,}', f'{b["cycles"]:,}',
            f'{b["cycles"] - a["cycles"]:,}', f'{b["retire0"] - a["retire0"]:,}',
            f'{b["cycles"] - a["cycles"] - b["retire0"] + a["retire0"]:,}']


def memory(a, b):
    return [LABELS[a["name"]], f'{a["roiInt"]:,}', f'{a["roiFp"]:,}',
            *[f'{v[k]:,}' for k in ("firstMiss", "read") for v in (a, b)],
            f'{b["replay"] - a["replay"]:,}']


def tables(rows):
    pairs = validate(rows)
    result = {}
    for fn in (performance, predictions, memory, whole):
        result[fn.__name__ + ".tex"] = "".join(
            " & ".join(fn(a, b)) + r" \\" + "\n" for a, b in pairs)
    return result


def combine(source):
    buf = io.StringIO()
    writer = None
    for name in LABELS:
        with (source / (name+".csv")).open() as f:
            r = csv.DictReader(f)
            if writer is None:
                writer = csv.DictWriter(buf, r.fieldnames, lineterminator="\n")
                writer.writeheader()
            require(r.fieldnames == writer.fieldnames, "schema")
            for row in r:
                require(row["name"] == name, name)
                writer.writerow(row)
    return buf.getvalue()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--from-runs", type=Path)
    p.add_argument("--write", action="store_true")
    cfg = p.parse_args()
    bundle = ROOT / "runs.csv"
    raw = combine(cfg.from_runs) if cfg.from_runs else bundle.read_text()
    panels = tables(read(raw))
    if cfg.write:
        bundle.write_text(raw)
        for name, text in panels.items():
            (ROOT / name).write_text(text)
    require(raw == bundle.read_text(), "stale receipts")
    for name, text in panels.items():
        require(text == (ROOT / name).read_text(), name)
    print(f"Checked {len(LABELS)} ordered pairs and {len(panels)} tables.")


if __name__ == "__main__":
    main()
