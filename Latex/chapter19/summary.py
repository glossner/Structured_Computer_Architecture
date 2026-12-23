"""Build the printed tables and time supplements from the published measurements."""
import argparse
import csv
from decimal import Decimal as D
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
from statistics import geometric_mean

HERE = Path(__file__).resolve().parent


# Freeze the inputs, reference design, expected checks and trace for each
# cohort. A different set of programs requires a separate comparison.
SUITE_SHA256 = {
    "rv32i": "fefe65a0627b562e116c2e02567ad83e3d678798834df4a71fcf8ec4b5f892e1",
    "zmmul": "46a29f11124854145ca9fa7e40c3cc9568d4f5903fb2e83c2aa574933f672f96",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def csv_text(rows):
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def period(row):
    # OpenSTA uses ps. Keep all four fractional digits of setup slack.
    value = D(1000) - D(str(row["slack_ps"]))
    require(value.is_finite() and value > 0, "Invalid setup period")
    return value


def compute(profiles, records):
    cores = records["designs"]
    ids = [p["id"] for p in profiles]
    measured = [p for p in profiles if p["source"] != "unmeasured"]
    require(len(ids) == len(set(ids)) and {p["id"] for p in measured} == cores.keys(),
            "Check the configuration list")
    suites = records["suites"]
    require({p["suite"] for p in measured} == suites.keys() == SUITE_SHA256.keys(), "Missing suite")
    for name, suite in suites.items():
        digest = sha256(json.dumps(suite, sort_keys=True).encode()).hexdigest()
        require(digest == SUITE_SHA256[name], f"Changed inputs or reference for {name}")
    cases, totals = [], []
    for p in profiles:
        require(all(re.fullmatch("[A-Za-z0-9 /-]+", p[k]) for k in ("label", "configuration")) and
                all(p[k].isdigit() and int(p[k]) > 0 for k in ("width", "stages", "rob", "prf")
                    if k == "width" or p[k]), f"Invalid row {p}")
    for p in measured:
        name = p["id"]
        suite = suites[p["suite"]]
        ref = suite["reference"]
        require(any(q["id"] == ref and q["suite"] == p["suite"] for q in profiles),
                f"Invalid reference for {name}")
        images = suite["images"]
        design, base = cores[name], cores[ref]
        require(design["cycles"].keys() == images.keys() == base["cycles"].keys(), f"Missing case for {name}")
        t, t0 = period(design), period(base)
        mhz = D(1_000_000) / t
        cycles, ref_cycles = design["cycles"], base["cycles"]
        for key in ("rtl_sha256", "netlist_sha256"):
            require(re.fullmatch("[0-9a-f]{64}", design[key]), f"Missing {key} for {name}")
        status = design["status"]
        require(status in ("completed", "timeout") and base["status"] == "completed",
                f"Invalid status or reference for {name}")
        valid = status == "completed"
        common = dict(suite=p["suite"], processor=name, status=status, reference=ref,
                      mapped_period_ps=f"{t:.4f}", mapped_MHz=f"{mhz:.6f}")
        for workload, image in images.items():
            count = image["retired"]
            c = cycles[workload]
            require(count > 0 and re.fullmatch("[0-9a-f]{64}", image["sha256"]), f"Invalid image {workload}")
            require((valid and type(c) is int and 0 < c <= image["limit"]) or (not valid and c is None),
                    f"Invalid cycles for {name}/{workload}")
            require(type(ref_cycles[workload]) is int and 0 < ref_cycles[workload] <= image["limit"],
                    f"Invalid reference cycles for {workload}")
            ref_time = ref_cycles[workload] * t0
            # cycles times ps per cycle, converted to microseconds only at output.
            value = c * t if valid else None
            cases.append(dict(**common, workload=workload, image_sha256=image["sha256"],
                              retired=count if valid else "", cycles=c if valid else "",
                              ipc=f"{count/c:.8f}" if valid else "",
                              time_us=f"{value/D(1_000_000):.10f}" if valid else "",
                              reference_us=f"{ref_time/D(1_000_000):.10f}",
                              normalized_time=f"{value/ref_time:.8f}" if valid else "",
                              speedup=f"{ref_time/value:.8f}" if valid else ""))
        if valid:
            ipc = geometric_mean(images[k]["retired"] / c for k, c in cycles.items())
            elapsed = sum(cycles.values()) * t
            baseline = sum(ref_cycles.values()) * t0
            gm_speedup = geometric_mean(float(ref_cycles[k] * t0 / (c * t)) for k, c in cycles.items())
        totals.append(dict(**common, label=p["label"], configuration=p["configuration"],
                           issue_width=p["width"], stages=p["stages"],
                           rob_slots=p["rob"], physical_registers=p["prf"],
                           completed=len(images) if valid else 0,
                           retired=sum(v["retired"] for v in images.values()) if valid else "",
                           cycles=sum(cycles.values()) if valid else "",
                           geomean_ipc=f"{ipc:.8f}" if valid else "",
                           geomean_Minst_s=f"{ipc*float(mhz):.6f}" if valid else "",
                           total_ms=f"{elapsed/D(1_000_000_000):.13f}" if valid else "",
                           normalized_total=f"{elapsed/baseline:.8f}" if valid else "",
                           total_speedup=f"{baseline/elapsed:.8f}" if valid else "",
                           geomean_speedup=f"{gm_speedup:.8f}" if valid else ""))
    for p in profiles:
        if p["source"] == "unmeasured":
            require(not p["suite"], f"Unmeasured core in comparison: {p['id']}")
            row = dict.fromkeys(totals[0], "")
            row.update(processor=p["id"], label=p["label"], configuration=p["configuration"],
                       status="unmeasured", issue_width=p["width"], stages=p["stages"], completed=0)
            totals.append(row)
    return cases, totals


def panel(totals, suite):
    lines = [r"% Derived from records.json and processors.csv by summary.py."]
    command = {"rv32i": "RiscvSuiteRows", "zmmul": "MultiplyRows", "": "UnmeasuredRows"}[suite]
    lines.append(rf"\newcommand{{\{command}}}{{%")
    for r in totals:
        if r["suite"] != suite:
            continue
        if not suite:
            cells = [r"\texttt{" + r["label"] + "}", r["issue_width"], r["stages"] or "---",
                     r["configuration"], "---", "---"]
            lines.append(" & ".join(cells) + r" \\")
            continue
        if r["processor"] in ("issue1", "reorder", "specu", "pair32"):
            lines.append(r"\midrule")

        def number(key, places):
            return f"{D(r[key]):.{places}f}" if r[key] else "---"

        cells = [r["label"], r["issue_width"], r["stages"] or "---"]
        if suite == "rv32i":
            cells.append(r["rob_slots"] or "---")
        cells += [number("geomean_ipc", 4), number("mapped_MHz", 1)]
        if suite == "rv32i":
            cells += [number("geomean_Minst_s", 1), number("total_ms", 2)]
        else:
            cells += [str(r["cycles"] or "---"), f"{D(r['total_ms'])*1000:.4f}" if r["total_ms"] else "---"]
        cells += [number("normalized_total", 3), number("total_speedup", 3)]
        lines.append(" & ".join(cells) + r" \\")
    lines.append("}")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if a published file has drifted")
    args = parser.parse_args()
    profiles = list(csv.DictReader((HERE / "processors.csv").read_text().splitlines()))
    records = json.loads((HERE / "records.json").read_text())
    cases, totals = compute(profiles, records)
    outputs = {"execution.csv": csv_text(cases), "summary.csv": csv_text(totals),
               "rv32i.tex": panel(totals, "rv32i"), "zmmul.tex": panel(totals, "zmmul"),
               "unmeasured.tex": panel(totals, "")}
    for name, text in outputs.items():
        path = HERE / name
        if args.check:
            require(path.read_text() == text, f"Regenerate {name}")
        else:
            path.write_text(text)
    print(f"{len(totals)} configurations, {len(cases)} cases, {sum(r['completed'] for r in totals)} completed.")


if __name__ == "__main__":
    main()
