"""Build the printed tables and time supplements from the published measurements."""
import argparse
import csv
from decimal import Decimal as D
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import call_tables
import indexed_tables
import retirement_tables
import target_tables
import audit_tables
import product_tables
import throughput_tables
import names_tables
import blocks_tables
import weighting_tables
import coremark_tables
import scalar_zmmul_tables
import fp_tables
import lsu_tables
import ports_tables
import carry64_tables
import stride64_tables
import rejoin64_tables
import packed64_tables
import retime64_tables
import supply64_tables
import taxonomy_tables
import smt_tables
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


def period(row, boundary):
    # OpenSTA uses ps. Keep all four fractional digits of setup slack.
    value = D(1000) - D(str(row[boundary + "_slack_ps"]))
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
        # Compute primary and reference time from the same clocked paths.
        t, t0 = period(design, "r2r"), period(base, "r2r")
        interface = period(design, "all_path")
        require(interface >= t, f"All-path period shorter than register path for {name}")
        mhz = D(1_000_000) / t
        cycles, ref_cycles = design["cycles"], base["cycles"]
        for key in ("rtl_sha256", "netlist_sha256"):
            require(re.fullmatch("[0-9a-f]{64}", design[key]), f"Missing {key} for {name}")
        status = design["status"]
        require(status in ("completed", "timeout") and base["status"] == "completed",
                f"Invalid status or reference for {name}")
        valid = status == "completed"
        common = dict(suite=p["suite"], processor=name, status=status, reference=ref,
                      mapped_r2r_period_ps=f"{t:.4f}", mapped_r2r_MHz=f"{mhz:.6f}",
                      mapped_all_period_ps=f"{interface:.4f}",
                      mapped_all_MHz=f"{D(1_000_000)/interface:.6f}")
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


def timing_rows(records):
    """Trace each frequency back to its two endpoints on one mapped netlist."""
    for name, design in records["designs"].items():
        row = dict(processor=name, status=design["status"], cells=design["cells"],
                   flops=design["flops"], area_um2=design["area_um2"])
        for boundary in ("r2r", "all_path"):
            ps = period(design, boundary)
            for field in ("start", "end", "slack_ps"):
                key = boundary + "_" + field
                row[key] = design[key]
            row[boundary + "_period_ps"] = f"{ps:.4f}"
            row[boundary + "_MHz"] = f"{D(1_000_000)/ps:.6f}"
        yield row


# Compare each variant with its own control on the same 22 images.
PAIRS = (("specu", "unified"), ("specu", "early"), ("specu", "combined"),
         ("combined", "balanced"), ("pair32", "quad32"), ("quad32", "quad64"),
         ("quad32", "deep"), ("deep", "retimed"), ("issue1", "staged"))


# Each revision changes one or more feedback paths. Compare neighboring
# trials as well as the selected designs against their original controls.
TRIALS = (
    ("staged", "cycle1"),
    ("cycle1", "cycle2"),
    ("cycle2", "cycle"),
    ("staged", "cycle"),
    ("retimed", "drain1"),
    ("drain1", "drain2"),
    ("drain2", "drain3"),
    ("drain3", "drain4"),
    ("drain4", "drain5"),
    ("drain5", "drain6"),
    ("drain6", "drain"),
    ("retimed", "drain"),
    ("drain", "simul1"),
    ("drain", "fusion"),
    ("drain", "fusion2"),
    ("fusion", "fusion2"),
    ("drain", "indexed"),
    ("drain", "stream"),
    ("drain", "sustained"),
    ("stream", "sustained"),
    ("sustained", "btb"),
    ("btb", "btbif"),
    ("sustained", "btbif"),
    ("btbif", "ras"),
    ("ras", "stack"),
    ("sustained", "stack"),
    ("stack", "ahead"),
    ("sustained", "ahead"),
    ("ahead", "checkpoint"),
    ("checkpoint", "prefix"),
    ("ahead", "prefix"),
    ("ahead", "relay"),
    ("relay", "tag"),
    ("ahead", "tag"),
    ("tag", "tandem"),
    ("tag", "scout"),
    ("tag", "coupled"),
    ("tandem", "coupled"),
    ("scout", "coupled"),
    ("retimed", "credit"),
    ("simul1", "solo1"),
)


def paired_rows(records):
    """Keep geometric mean rate and time for one pass through the suite distinct."""
    for base, variant in PAIRS + TRIALS:
        before, after = (records["designs"][k] for k in (base, variant))
        b, a = before["cycles"], after["cycles"]
        require(before["status"] == after["status"] == "completed" and
                b.keys() == a.keys() == records["suites"]["rv32i"]["images"].keys(),
                f"Unmatched runs for {base}/{variant}")
        if (base == "checkpoint" or variant in ("retimed", "staged", "simul1", "fusion", "fusion2") or
                (base, variant) in (("btb", "btbif"), ("relay", "tag")) or base in ("drain4", "drain5", "drain6")):
            require(a == b, f"Retiming changed cycle counts for {variant}")
        # Equal instruction counts for each pair cancel in this IPC ratio.
        ipc = D(str(geometric_mean(b[k] / a[k] for k in b)))
        clock = period(before, "r2r") / period(after, "r2r")
        speedup = D(sum(b.values())) / sum(a.values()) * clock
        area = D(str(after["area_um2"])) / D(str(before["area_um2"]))

        def percent(ratio):
            return f"{100 * (ratio - 1):.6f}"

        yield dict(baseline=base, variant=variant, ipc_pct=percent(ipc),
                   clock_pct=percent(clock), area_pct=percent(area),
                   rate_pct=percent(ipc * clock), total_time_pct=percent(1 / speedup),
                   total_speedup=f"{speedup:.8f}")


def changes_panel(pairs):
    lines = [r"% Derived from records.json by summary.py.", r"\newcommand{\ChangeRows}{%"]
    for pair in pairs:
        cells = [r"\texttt{" + pair[k] + "}" for k in ("baseline", "variant")]
        for key in ("ipc_pct", "clock_pct", "area_pct", "rate_pct", "total_time_pct"):
            value = D(pair[key])
            cells.append("$" + (f"{value:+.2f}" if value else "0.00") + "$")
        lines.append(" & ".join(cells) + r" \\")
    return "\n".join(lines + ["}", ""])


def trial_panel(totals, records):
    """Give each candidate its own clock and its own complete cycle count."""
    lines = [r"% Derived by summary.py.", r"\newcommand{\BudgetRows}{%"]
    for row in totals:
        key = row["processor"]
        if key not in {"staged", "retimed"} and not key.startswith(("cycle", "drain")):
            continue
        if key == "retimed":
            lines.append(r"\midrule")
        design = records["designs"][key]
        cells = [row["label"], f"{int(row['cycles']):,}", f"{D(row['geomean_ipc']):.4f}",
                 f"{period(design, 'r2r'):,.3f}", f"{D(str(design['area_um2'])):,.1f}",
                 f"{D(row['total_ms']):.3f}"]
        lines.append(" & ".join(cells) + r" \\")
    return "\n".join(lines + ["}", ""])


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
        cells += [number("geomean_ipc", 4), number("mapped_r2r_MHz", 1)]
        # Only print a second clock where the full interface is stricter.
        cells.append(number("mapped_all_MHz", 1)
                     if r["mapped_all_period_ps"] != r["mapped_r2r_period_ps"] else "$=$")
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
    pairs = list(paired_rows(records))
    outputs = {"calls.tex": call_tables.render(records, call_tables.read()),
               "indexed.tex": indexed_tables.render(records, indexed_tables.read()),
               "smt.tex": smt_tables.render(records, smt_tables.read()),
               "comparisons.csv": csv_text(pairs), "changes.tex": changes_panel(pairs[:len(PAIRS)]),
               "trials.tex": trial_panel(totals, records),
               "timing.csv": csv_text(list(timing_rows(records))),
               "execution.csv": csv_text(cases), "summary.csv": csv_text(totals),
               "rv32i.tex": panel(totals, "rv32i"), "zmmul.tex": panel(totals, "zmmul"),
               "unmeasured.tex": panel(totals, "")}
    outputs.update(retirement_tables.render(records, retirement_tables.read()))
    outputs.update(target_tables.render(records, target_tables.read()))
    outputs.update(audit_tables.render(records, audit_tables.read()))
    outputs.update(product_tables.render(records, product_tables.read()))
    outputs.update(throughput_tables.render(records, throughput_tables.read()))
    outputs.update(names_tables.render(records, names_tables.read()))
    outputs.update(blocks_tables.render(records, blocks_tables.read()))
    outputs["ilp/weighting.tex"] = weighting_tables.render(weighting_tables.read())
    outputs["coremark/panels.tex"] = coremark_tables.render(coremark_tables.read())
    outputs.update(scalar_zmmul_tables.render(scalar_zmmul_tables.read(), timing_rows(records), csv_text))
    outputs.update(fp_tables.render(fp_tables.read(), csv_text))
    outputs.update(lsu_tables.render(lsu_tables.read(), csv_text))
    outputs.update(ports_tables.render(ports_tables.read(), csv_text))
    outputs.update(carry64_tables.render(carry64_tables.read(), csv_text))
    outputs.update(stride64_tables.render(stride64_tables.read(), csv_text))
    outputs.update(rejoin64_tables.render(rejoin64_tables.read(), csv_text))
    outputs.update(packed64_tables.render(packed64_tables.read(), csv_text))
    outputs.update(retime64_tables.render(retime64_tables.read(), csv_text))
    outputs.update(supply64_tables.render(supply64_tables.read(), csv_text))
    outputs.update(taxonomy_tables.render(records, taxonomy_tables.read()))
    for name, text in outputs.items():
        path = HERE / name
        if args.check:
            require(path.read_text() == text, f"Regenerate {name}")
        else:
            path.write_text(text)
    print(f"{len(totals)} configurations, {len(cases)} cases, {sum(r['completed'] for r in totals)} completed.")


if __name__ == "__main__":
    main()
