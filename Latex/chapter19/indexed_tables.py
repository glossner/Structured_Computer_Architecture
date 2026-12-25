"""Validate the D7 ADD/load experiment, including the independent no-fold control."""
import csv
from decimal import Decimal as D
from itertools import product
from pathlib import Path

from call_tables import check, index, metrics, paths

ROOT = Path(__file__).resolve().parent / "indexed"
CORES = ("drain", "indexed")
FAMILIES = {
    "indexedLoad": "ADD, load",
    "indexedZero": r"\quad Displacement zero",
    "shifts": "SLLI, SRLI or SRAI",
    "equalShift": r"\quad Equal nonzero shifts",
    "scaledAdd": "SLLI, ADD",
    "luiAddi": "LUI, ADDI",
    "auipcAddi": "AUIPC, ADDI",
}


def read():
    return {k: list(csv.DictReader((ROOT / (k + ".csv")).read_text().splitlines()))
            for k in ("census", "suite", "controls", "timing", "stages")}


def render(records, data):
    images = records["suites"]["rv32i"]["images"]
    census = index(data["census"], "name", "family")
    suite = index(data["suite"], "core", "name")
    timing = index(data["timing"], "core")
    stages = index(data["stages"], "core", "group")
    families = FAMILIES.keys() | {"zext16", "sext16", "zext8", "sext8"}
    check(set(census) == set(product(images, families)) and set(suite) == set(product(CORES, images))
          and set(timing) == set(product(CORES)) and {c for c, g in stages} == set(CORES), "coverage")
    for (name, family), row in census.items():
        n, sites, pairs, same = (int(row[k]) for k in ("retired", "sites", "dynamic", "overwrite"))
        check(row["trace"] == images[name]["trace"] and n == images[name]["retired"]
              and 0 <= same <= pairs < n and 0 <= sites <= pairs
              and bool(sites) == bool(pairs), (name, family))
    out = [r"% Derived by summary.py from indexed/ and records.json.", r"\newcommand{\IndexCensusRows}{%"]
    for family, label in FAMILIES.items():
        counts = [sum(int(census[n, family][k]) for n in images) for k in ("sites", "dynamic", "overwrite")]
        out.append(" & ".join([label] + [f"{v:,}" for v in counts]) + r" \\")
    out.extend(["}", r"\newcommand{\IndexSuiteRows}{%"])
    for core, label in zip(CORES, ("D7", "Index")):
        design, t = records["designs"][core], timing[core,]
        groups = {g: row for (c, g), row in stages.items() if c == core}
        paths(design, t, groups)
        for group in ("indexedPairs", "indexedSlots"):
            check((group in groups) == (core == "indexed"), group)
        for name, ref in images.items():
            r = suite[core, name]
            count = int(r["indexedLoads"])
            check(r["trace"] == ref["trace"] and r["image_sha256"] == ref["sha256"] and
                  int(r["cycles"]) == design["cycles"][name] and int(r["result"]) == ref["expected"]
                  and int(r["retired"]) == ref["retired"] and 0 <= count <= int(r["eligibleLoads"])
                  and r["eligibleLoads"] == census[name, "indexedZero"]["dynamic"]
                  and (core == "indexed" or count == 0), (name, core))
            metrics(r, t, "indexedLoads")

        def total(field):
            return sum(int(suite[core, n][field]) for n in images)

        cycles = total("cycles")
        cells = [label, f"{total('macros'):,}", f"{total('issued'):,}", f"{cycles:,}",
                 f"{D(total('retired'))/cycles:.5f}", f"{D(t['um2']):,.1f}", f"{cycles*D(t['r2r'])/10**9:.3f}"]
        out.append(" & ".join(cells) + r" \\")
    out.extend(["}", r"\newcommand{\IndexLoopRows}{%"])
    controls = index(data["controls"], "image", "wait", "core")
    # Independent kernel instruction counts, retired pairs, same-packet pairs and checksums.
    expected = {"index_chain": (912, 256, 256, "00003e00"), "index_stream": (2710, 768, 512, "3ac07780"),
                "index_edges": (43, 2, 1, "ffff8005")}
    check(set(controls) == set(product(expected, ("0", "6"), CORES)), "directed coverage")
    for (image, wait, core), r in controls.items():
        n, pairs, folds, checksum = expected[image]
        ref = controls[image, "0", "drain"]
        check((int(r["retired"]), int(r["eligibleLoads"])) == (n, pairs) and
              r["sha256"] == ref["sha256"] and r["signature"] == ref["signature"] and
              r["signature"].split()[0] == checksum and (int(r["waitCycles"]) > 0) == (wait == "6")
              and int(r["indexedLoads"]) == (folds if core == "indexed" else 0), image)
        metrics(r, timing[core,], "indexedLoads")
    for image, label in (("index_chain", "Chain"), ("index_stream", "Stream"), ("index_edges", "Edges")):
        before, after = (controls[image, "0", c] for c in CORES)
        cells = [label] + [f"{int(after[k]):,}" for k in ("retired", "eligibleLoads", "indexedLoads")]
        for r in (before, after):
            cells += [f"{int(r['cycles']):,}", f"{D(r['ipc']):.4f}", f"{D(r['r2r_us']):.4f}"]
        out.append(" & ".join(cells) + r" \\")
    return "\n".join(out + ["}", ""])
