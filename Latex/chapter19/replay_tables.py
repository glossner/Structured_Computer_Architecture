"""Recompute the matched timing comparison from the two sets of receipts."""
import argparse
import csv
from decimal import Decimal as D
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import statistics

import replay_multiply
import replay_legacy
import replay_fp
import replay_pairs
import replay_paths
import replay_coremark
import replay_turnover
import replay_smt
import replay_cadence
import replay_clocks
import replay_budgets
import replay_compiler
import replay_products
import replay_gu
import replay_access
import replay_branch

BASE = Path(__file__).resolve().parent
DATA = BASE / "replay"
WIDTH = ["issue" + str(w) for w in range(1, 5)]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rows(path):
    with path.open(newline="") as src:
        return list(csv.DictReader(src))


def unique(records, field):
    indexed = {r[field]: r for r in records}
    require(len(indexed) == len(records), f"Duplicate {field}")
    return indexed


def csv_text(records):
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=records[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return output.getvalue()


def check_inputs():
    pins = json.loads((DATA / "inputs.json").read_text())
    require(pins["record"] == sha256((BASE / "records.json").read_bytes()).hexdigest(),
            "The reference measurements changed")
    require(set(pins["s3_suites"]) == {"original", "finish", "major"} and
            len(set(pins["s3_suites"].values())) == 1, "S3 observations differ")
    return pins["mapped_inputs"]


def check_run(row, image, design, scalar):
    name = row["program"]
    require(row["image_sha256"] == image["sha256"], f"{name} image")
    if row["timeout"]:
        require(row["processor"] == "zmul" and int(row["timeout"]) == image["limit"]
                and design["status"] == "timeout"
                and not any(row[k] for k in ("result", "retired", "cycles", "trace")),
                "A timeout has no completion rate")
        return
    require(design["status"] == "completed", f"{name} status")
    require(int(row["result"]) == image["expected"], f"{name} result")
    require(int(row["retired"]) == image["retired"], f"{name} retired")
    require(int(row["cycles"]) == design["cycles"][name], f"{name} cycles")
    require(row["trace"] == ("" if scalar else image["trace"]), f"{name} retirement trace")


def check_mapping(row):
    for field in ("rtl_sha256", "measurements_sha256", "netlist_sha256", "revision"):
        expected = 40 if field == "revision" else 64
        require(re.fullmatch(rf"[a-f0-9]{{{expected}}}", row[field]), field)
    for path in ("r2r", "all"):
        ps = D(row[path + "_ps"])
        require(ps > 0 and abs(D(10**6) / ps - D(row[path + "_MHz"])) < D("0.000001"),
                f"Clock and period disagree for {path}")
    require(D(row["all_ps"]) == max(D(row["r2r_ps"]), D(row["interface_ps"])),
            "Unrestricted clock is inconsistent with path groups")


def archived_product_trace(key, image, point, archive):
    """The suite selects the binary. The multiplier study also records the retirements."""
    fields = {k: (None if v == "" else v if k in {"name", "opt", "isa", "sha256", "trace_sha256"}
                  else int(v)) for k, v in archive[key].items() if k not in {"core", "design"}}
    require(all(fields[k] == v for k, v in image.items()), f"{key} DSP reference")
    payload = json.dumps({"dsp_bench": fields}, sort_keys=True, separators=(",", ":")).encode()
    require(sha256(payload).hexdigest() == point["measurements_sha256"], f"{key} DSP counters")
    return dict(image, trace=fields["trace_sha256"])


def pair(mapping, runs):
    book = json.loads((BASE / "records.json").read_text())
    profiles = unique(rows(BASE / "processors.csv"), "id")
    require({r["processor"] for r in runs} == set(mapping), "Unpaired results")
    archive = unique(rows(BASE / "products" / "archive.csv"), "core")
    summary, programs = {}, []
    for key, point in mapping.items():
        check_mapping(point)
        profile = profiles[key]
        image_set = book["suites"][profile["suite"]]["images"]
        design = book["designs"][key]
        entries = unique([r for r in runs if r["processor"] == key], "program")
        require(entries.keys() == image_set.keys(), f"{key} missing or extra images")
        before = 1000 - D(str(design["r2r_slack_ps"]))
        after = D(point["r2r_ps"])
        prior_all = 1000 - D(str(design["all_path_slack_ps"]))
        current_all = D(point["all_ps"])
        require(prior_all >= before and current_all >= after, f"{key} timing boundary")
        for name, row in entries.items():
            image = image_set[name]
            if profile["source"] == "products":
                require(name == "dsp_bench" and key in archive, f"{key} archived DSP only")
                image = archived_product_trace(key, image, point, archive)
            check_run(row, image, design, profile["source"] == "scalar")
            if row["timeout"]:
                continue
            cycles = int(row["cycles"])
            programs.append(dict(processor=key, program=name, cycles=cycles,
                                 prior_us=cycles * before / 10**6,
                                 replay_us=cycles * after / 10**6,
                                 prior_all_us=cycles * prior_all / 10**6,
                                 replay_all_us=cycles * current_all / 10**6))
        if design["status"] != "completed":
            continue
        group = list(entries.values())
        clocks = sum(int(r["cycles"]) for r in group)
        retired = sum(int(r["retired"]) for r in group)
        gm = statistics.geometric_mean(int(r["retired"]) / int(r["cycles"]) for r in group)
        summary[key] = dict(suite=profile["suite"], processor=key, images=len(group),
                            retired=retired, cycles=clocks,
                            total_ipc=f"{D(retired)/clocks:.9f}", geomean_ipc=f"{gm:.9f}",
                            prior_ps=before, replay_ps=after, prior_all_ps=prior_all,
                            all_ps=current_all,
                            r2r_MHz=point["r2r_MHz"], all_MHz=point["all_MHz"],
                            prior_ms=clocks * before / 10**9, replay_ms=clocks * after / 10**9,
                            prior_all_ms=clocks * prior_all / 10**9,
                            replay_all_ms=clocks * current_all / 10**9,
                            prior_um2=design["area_um2"], replay_um2=point["area_um2"])
    for s in summary.values():
        ref = summary[book["suites"][s["suite"]]["reference"]]
        s["time_relative"] = f"{s['replay_ms']/ref['replay_ms']:.9f}"
        s["speedup"] = f"{ref['replay_ms']/s['replay_ms']:.9f}"
    return summary, programs


def check_factors(s3, crossed, mapping, tools):
    expected = {"y52r": ("", "reference"), "y66r": ("y52r", "yosys"),
                "y72r": ("y52r", "yosys"), "middleabc": ("y66r", "yosys-abc"),
                "modernabc": ("y72r", "yosys-abc"), "generator": ("modernabc", "rtl"),
                **{"cells" + v: ("generator", "view") for v in ("oa", "ao", "full")}}
    require(set(s3) == set(expected), "Incomplete S3 matrix")
    prior = json.loads((BASE / "records.json").read_text())["designs"]
    for name, (base, change) in expected.items():
        row = s3[name]
        require((row["base"], row["changed"]) == (base, change), f"Pair for {name}")
        require(row["cec"] == ("equivalent" if base else "reference"), f"Unchecked {name}")
        if base:
            differences = [k for k in ("yosys", "yosys-abc", "sta", "rtl", "view")
                           if row[k] != s3[base][k]]
            require(differences == [change], f"Extra change in {name}")
        require(int(row["cycles"]) == sum(prior["cycle"]["cycles"].values()) and
                D(row["r2r_ms"]) == D(row["cycles"]) * D(row["r2r_ps"]) / 10**9,
                f"Timing estimate for {name}")
    require(s3["y52r"]["netlist_sha256"] == prior["cycle"]["netlist_sha256"] and
            s3["modernabc"]["netlist_sha256"] == s3["generator"]["netlist_sha256"] ==
            mapping["cycle"]["netlist_sha256"], "S3 netlist pair")
    y = dict(p=s3["y52r"]["yosys"], m=tools["yosys"])
    a = dict(p=s3["y52r"]["yosys-abc"], m=tools["abc"])
    for key in ("issue2", "issue3"):
        group = unique([r for r in crossed if r["processor"] == key], "build")
        require(set(group) == {"pp", "pm", "mp", "mm"}, f"Incomplete {key} matrix")
        for build, row in group.items():
            require(row["input"] == prior[key]["rtl_sha256"] and
                    row["yosys"] == y[build[0]] and row["abc"] == a[build[1]] and
                    row["sta"] == s3["y52r"]["sta"], f"Input drift at {key} {build}")
        for mode, point in [("pp", prior[key]), ("mm", mapping[key])]:
            require(group[mode]["netlist_sha256"] == point["netlist_sha256"],
                    f"{key} mapping {mode}")
            period = (1000 - D(str(point["r2r_slack_ps"])) if mode == "pp"
                      else D(point["r2r_ps"]))
            require(D(group[mode]["r2r_ps"]) == period, f"{key} period {mode}")


def render():
    tools = check_inputs()
    mapping = unique(rows(DATA / "mapping.csv"), "processor")
    summary, programs = pair(mapping, rows(DATA / "runs.csv"))
    s3 = unique(rows(DATA / "factors.csv"), "id")
    crossed = rows(DATA / "widths.csv")
    check_factors(s3, crossed, mapping, tools)
    replay_paths.check(rows(DATA / "issue_paths.csv"), mapping)
    out = ["% Generated by replay_tables.py"]
    out.append(r"\newcommand{\ReplayWidthRows}{%")
    for key in WIDTH:
        r = summary[key]
        out.append(f"{key[-1]} & {r['cycles']:,} & {D(r['total_ipc']):.3f} & "
                   f"{r['prior_ps']:.2f} & {r['replay_ps']:.2f} & "
                   f"{r['prior_ms']:.2f} & {r['replay_ms']:.2f} " + r"\\")
    out.extend(["}", r"\newcommand{\ReplayCrossRows}{%"])
    ver = dict(p="0.52", m="0.72")
    for build in ("pp", "mp", "pm", "mm"):
        a, b = [D(next(r["r2r_ps"] for r in crossed
                       if r["build"] == build and r["processor"] == k)) for k in WIDTH[1:3]]
        t2 = a * summary["issue2"]["cycles"] / 10**9
        t3 = b * summary["issue3"]["cycles"] / 10**9
        winner = 2 if t2 < t3 else (3 if t2 > t3 else "tie")
        out.append(f"{ver[build[0]]} & {ver[build[1]]} & {a:.2f} & {b:.2f} & "
                   f"{t2:.2f} & {t3:.2f} & {winner} " + r"\\")
    for label, designs in [
        ("Window", ("pair32", "quad32", "quad64")),
        ("Control", ("specu", "unified", "early", "combined", "balanced")),
    ]:
        out.extend(["}", r"\newcommand{\Replay" + label + "Rows}{%"])
        for key in designs:
            r = summary[key]
            out.append(r"\texttt{" + key + "} & " +
                       f"{r['cycles']:,} & {D(r['total_ipc']):.4f} & "
                       f"{r['replay_ps']:,.2f} & {D(r['all_ps']):,.2f} & "
                       f"{r['prior_ms']:,.2f} & {r['replay_ms']:,.2f} " + r"\\")
    out.extend(["}", r"\newcommand{\ReplayStageRows}{%"])
    for name, key in (("Staged 1", "staged"), ("S1", "cycle1"),
                      ("S2", "cycle2"), ("S3", "cycle")):
        r = summary[key]
        require(r["replay_ps"] == D(r["all_ps"]), f"Interface also limits {key}")
        out.append(f"{name} & {r['cycles']:,} & {r['prior_ps']:,.2f} & "
                   f"{r['replay_ps']:,.2f} & {r['prior_ms']:,.2f} & {r['replay_ms']:,.2f} " + r"\\")
    out.extend(["}", r"\newcommand{\ReplayDrainRows}{%"])
    for i, key in enumerate(("drain1", "drain2", "drain3", *replay_paths.KEYS), start=1):
        r = summary[key]
        require(r["replay_ps"] == D(r["all_ps"]), f"Check the interface on D{i}")
        out.append(f"D{i} & {r['cycles']:,} & {r['prior_ps']:,.4f} & "
                   f"{r['replay_ps']:,.4f} & {r['prior_ms']:,.3f} & "
                   f"{r['replay_ms']:,.3f} " + r"\\")
    out.extend(["}", r"\newcommand{\ReplayDspRows}{%"])
    for name, key in (("Shared", "d7mul"), ("Local A", "mul4a"), ("Local B", "mul4b"),
                      ("Local C", "mul4"), ("Flow", "mulflow"), ("Pair", "muladd"),
                      ("Flow64", "flow64"), ("Pair64", "pair64")):
        r = summary[key]
        out.append(f"{name} & {r['cycles']:,} & {r['prior_ps']:,.2f} & {r['replay_ps']:,.2f} & "
                   f"{r['all_ps']:,.2f} & {1000*r['replay_ms']:.4f} & "
                   f"{1000*r['replay_all_ms']:.4f} " + r"\\")
    out.append("}")
    # The ten 100-iteration timers have a separate measurement interval.
    return {**replay_branch.render(BASE, rows, csv_text),
            **replay_access.render(BASE, rows, csv_text),
            **replay_gu.render(BASE, rows, csv_text),
            **replay_products.render(BASE, rows, csv_text),
            **replay_compiler.render(BASE, rows, csv_text),
            **replay_budgets.render(BASE, rows, csv_text),
            **replay_clocks.render(BASE, rows, csv_text),
            **replay_cadence.render(BASE, rows, csv_text),
            **replay_smt.render(BASE, rows, csv_text, mapping["drain"]),
            **replay_fp.render(BASE, rows, csv_text),
            **replay_turnover.render(BASE, rows, csv_text, mapping, summary),
            **replay_coremark.render(BASE, rows, csv_text),
            **replay_pairs.render(BASE, rows, csv_text, summary),
            **replay_multiply.render(BASE, rows, csv_text),
            **replay_legacy.render(BASE, rows, csv_text),
            "paired.csv": csv_text(list(summary.values())), "times.csv": csv_text(programs),
            "width_rows.tex": "\n".join(out) + "\n"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for path, body in render().items():
        if args.check:
            require((DATA / path).read_text() == body, f"Regenerate {path}")
        else:
            (DATA / path).write_text(body)
