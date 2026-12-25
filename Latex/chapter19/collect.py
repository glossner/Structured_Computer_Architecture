"""Extract the small, portable Chapter 19 record from the original run directories."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from replay_scalars import DSP, require

HERE = Path(__file__).resolve().parent


def load(path):
    return json.loads(path.read_text())


def check_timing(folder):
    # Check the actual SDC written by OpenSTA, including port counts.
    log = (folder / "sta.log").read_text()
    inv = re.search(r"Inventory \d+ registers (\d+) data_inputs (\d+) outputs", log)
    require(inv and " time 1ps" in log and " capacitance 1fF" in log, f"Units or inventory at {folder}")
    inputs, outputs = map(int, inv.groups())
    commands = Counter()
    for line in (folder / "constraints.sdc").read_text().splitlines():
        if not line or line.startswith(("#", "current_design ")):
            continue
        commands[line.split(" [")[0]] += 1
    expected = {"create_clock -name clk -period 1000.0000": 1,
                "set_input_delay 0.0000 -clock": inputs, "set_input_transition 50.0000": inputs,
                "set_output_delay 0.0000 -clock": outputs, "set_load -pin_load 2.0000": outputs}
    require(commands == expected, f"Different timing constraints at {folder}: {commands}")
    netlist = (folder / "netlist.sha256").read_text().split()[0]
    require(sha256((folder / "netlist.v").read_bytes()).hexdigest() == netlist, f"Stale netlist at {folder}")
    rtl = sorted((folder / "rtl.sha256").read_text().splitlines(), key=lambda x: x.split()[1])
    digest = sha256(("\n".join(rtl) + "\n").encode()).hexdigest()
    return digest, netlist


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("code", "study", "scalars", "mapped", "zmap", "liberty", "lef", "out"):
        parser.add_argument("--" + field, type=Path, required=True)
    args = parser.parse_args()
    pd = args.code / "physical_design/asap7"
    sys.path.insert(0, str(pd.resolve()))
    from report import areas, row  # KryptoNyte checks the library hash, LEF, netlist area and STA paths.
    area = areas(args.liberty, args.lef)
    expected = (pd / "inputs.sha256").read_text().splitlines()
    manifest = load(args.study / "manifest.json")
    require(len(manifest) == 22 and sum(v["retired"] for v in manifest.values()) == 236802283,
            "Unexpected RV32I suite")
    widths = load(args.study / "measurements.json")
    require(widths.keys() == manifest.keys(), "Missing width result")
    # Preserve one reference trace hash per image. Scalar models expose the
    # mailbox and retire count, without the full width-study retirement port.
    for name, ref in manifest.items():
        ref["trace"] = widths[name]["1"]["trace"]
        require(re.fullmatch("[0-9a-f]{64}", ref["trace"]), f"Reference trace for {name}")
    suites = {"rv32i": {"reference": "issue1", "images": manifest},
              "zmmul": {"reference": "zfe", "images": {"dsp_bench": DSP}}}
    records = {}
    for config in csv.DictReader((HERE / "processors.csv").read_text().splitlines()):
        key, source, suite = config["id"], config["source"], config["suite"]
        if source == "unmeasured":
            continue
        require(key not in records, f"Repeated configuration {key}")
        folder = (args.mapped if suite == "rv32i" else args.zmap) / key
        digest, netlist = check_timing(folder)
        timing = row(folder, area, {})
        if source == "scalar":
            runs = load(args.scalars / (key + ".json"))
            require(digest == (args.scalars / key / "rtl.sha256").read_text().strip(),
                    f"Scalar simulation and mapping differ for {key}")
        elif source == "width":
            runs = {name: by_width[config["width"]] for name, by_width in widths.items()}
        elif source == "retiming":
            runs = load(args.study / (key + ".json"))
            control = {"staged": {n: v["1"] for n, v in widths.items()},
                       "retimed": load(args.study / "deep.json")}[key]
            require(runs == control, f"Changed counters or retirement streams for {key}")
        elif source == "smt" and key == "simul1":
            from smt.physical import RTL
            require(digest == RTL[key], "Different SimulNyte control elaboration")
            rows = list(csv.DictReader((HERE / "smt/smt-harts.csv").read_text().splitlines()))
            solo = [r for r in rows if r["batch"].startswith("copies-") and r["harts"] == "1"]
            require(len(solo) == len(manifest), "Expected one solo batch of each image")
            runs = {r["name"]: dict(cycles=int(r["cycles"]), retired=int(r["retired"]),
                                    result=int(r["result"]), trace=r["trace"]) for r in solo}
            require({k: r["cycles"] for k, r in runs.items()} == records["drain"]["cycles"],
                    "Solo SimulNyte timing differs from D7")
        elif source in ("fusion", "indexed", "retirement", "targets", "repair", "throughput", "names", "blocks"):
            folder = "calls" if source == "fusion" else source
            def experiment_rows(table):
                data = (HERE / folder / (table + ".csv")).read_text().splitlines()
                return [r for r in csv.DictReader(data) if r["core"] == key]
            physical = experiment_rows("timing")
            require(len(physical) == 1 and physical[0]["rtl_sha256"] == digest and
                    physical[0]["netlist_sha256"] == netlist, f"Different hardware for {key}")
            measured = experiment_rows("suite")
            if source in ("retirement", "targets", "repair", "throughput", "names", "blocks"):
                measured = [r for r in measured if r["build"] == "o1"]
                require(all(r["name"] in manifest and r["image_sha256"] == manifest[r["name"]]["sha256"]
                            for r in measured), f"Retirement image mismatch for {key}")
            require(len(measured) == len(manifest), f"Expected one run per image for {key}")
            runs = {r["name"]: dict(cycles=int(r["cycles"]), retired=int(r["retired"]),
                                    result=int(r["result"]), trace=r["trace"]) for r in measured}
        elif source == "products":
            def product(table):
                return csv.DictReader((HERE / "products" / (table + ".csv")).read_text().splitlines())
            sample, = [r for r in product("archive") if r["core"] == key]
            proof, = [r for r in product("timing") if r["design"] == sample["design"]]
            require(proof["rtl_manifest_sha256"] == digest and proof["netlist_sha256"] == netlist,
                    f"Different product hardware for {key}")
            require(sample["sha256"] == DSP["sha256"] and sample["name"] == "dsp"
                    and sample["trace_sha256"] == next(product("archive"))["trace_sha256"],
                    f"Different archive or product stream for {key}")
            runs = {"dsp_bench": dict(cycles=int(sample["cycles"]), retired=int(sample["retired"]),
                                      result=int(sample["expected"]))}
        elif source == "window":
            runs = load(args.study / (key + ".json"))
        else:
            raise ValueError(f"Unknown source {source}")
        if suite == "rv32i" and source not in ("smt", "fusion", "indexed", "retirement", "targets", "repair", "throughput", "names", "blocks"):
            require(f"{digest}  {key}" in expected, f"Unrecognized mapped RTL for {key}")
        if key == "balanced":
            require(runs == load(args.study / "combined.json"), "Recovery counters changed")
        if key in ("drain5", "drain6", "drain"):
            require(runs == load(args.study / "drain4.json"), f"Timing change altered D4 events in {key}")
        images = suites[suite]["images"]
        require(runs.keys() == images.keys(), f"Different images for {key}")
        samples = {}
        for name, ref in images.items():
            r = runs[name]
            if key == "zmul":
                require(r == {"timeout": ref["limit"]}, "Revalidate the one-step multiplier")
                samples[name] = None
                continue
            require(r["retired"] == ref["retired"] and r["result"] == ref["expected"] and
                    0 < r["cycles"] <= ref["limit"], f"Failed validation {key}/{name}")
            if source not in ("scalar", "products"):
                require(r["trace"] == ref["trace"], f"Different retirement trace {key}/{name}")
            samples[name] = r["cycles"]
        status = "timeout" if key == "zmul" else "completed"
        # The public flow's convenience frequency includes pins. Read both
        # reports explicitly so an observation output cannot set the core rate.
        records[key] = dict(status=status, rtl_sha256=digest, netlist_sha256=netlist,
                            cells=timing["cells"], flops=timing["flops"], area_um2=timing["um2"],
                            r2r_slack_ps=round(1000 - timing["r2r"], 4),
                            r2r_start=timing["r2r_from"], r2r_end=timing["r2r_to"],
                            all_path_slack_ps=round(1000 - timing["overall"], 4),
                            all_path_start=timing["overall_from"], all_path_end=timing["overall_to"],
                            cycles=samples)
    args.out.write_text(json.dumps(dict(suites=suites, designs=records), indent=2) + "\n")


if __name__ == "__main__":
    main()
