"""Collect the limiting register paths from four mapped ASAP7 replays."""
import argparse
import csv
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

KEYS = ("drain4", "drain5", "drain6", "drain")
# OpenSTA under the ideal 1,000 ps constraints used by the replay.
ARC = re.compile(r"^\s*(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+"
                 r"([\^v])\s+(\S+)/(\w+)\s+\((\w+)_ASAP7_75t_R\)$", re.M)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def extract(folder):
    point = json.loads((folder / "receipt.json").read_text())["mapped_tt"]
    with (folder / "netlist.v").open("rb") as source:
        digest = sha256()
        for chunk in iter(lambda: source.read(1048576), b""):
            digest.update(chunk)
    require(digest.hexdigest() == point["netlist_sha256"], f"{folder} netlist")
    report = (folder / "r2r.rpt").read_text()
    names = json.loads((folder / "registers.json").read_text())
    launch, capture = re.findall(r"^(?:Startpoint|Endpoint): (\S+)", report, re.M)
    require([names[launch], names[capture]] == point["r2r_path"], f"{folder} endpoints")
    setup, = re.findall(r"^\s*-([\d.]+)\s+[\d.]+\s+library setup time", report, re.M)
    slack, = re.findall(r"^\s*([-\d.]+)\s+slack \(", report, re.M)
    require(1000 - D(slack) == D(str(point["r2r_ps"])), f"{folder} slack")
    arcs = ARC.findall(report)
    require(arcs and arcs[0][6] == launch and f"{capture}/D " in report,
            f"{folder} data path")
    rows = []
    for fanout, load, slew, delay, at, edge, _, pin, cell in arcs:
        rows.append(dict(processor=folder.name, cell=cell, pin=pin, edge=edge,
                         fanout=fanout, load_ff=load, slew_ps=slew, delay_ps=delay,
                         arrival_ps=at, setup_ps=""))
    rows[-1]["setup_ps"] = setup
    return rows


def check(records, mapping):
    """Test the stages separately from the headline cycle counts."""
    require({r["processor"] for r in records} == set(KEYS), "path coverage")
    paths = {k: [r for r in records if r["processor"] == k] for k in KEYS}
    for k, path in paths.items():
        t = D(0)
        require(path[0]["pin"] == "QN", k + " launch")
        for row in path:
            arrival = D(row["arrival_ps"])
            # Four decimals per value. The difference of successive printed
            # arrivals can deviate from a printed delay by one last place.
            require(abs(arrival - t - D(row["delay_ps"])) <= D("0.0001"), k + " arc")
            t = arrival
        require(abs(t + D(path[-1]["setup_ps"]) - D(mapping[k]["r2r_ps"])) <= D("0.0001"),
                k + " period")
    require(len({mapping[k]["netlist_sha256"] for k in KEYS}) == 4, "duplicate netlist")
    require(mapping["drain4"]["r2r_path"] == "pc[3] -> fTaken_0", "lookup endpoints")
    require(all(mapping[k]["r2r_path"] == "pending_1[2] -> read_1_u_decoded_op_pc[0]"
                for k in KEYS[1:]), "issue endpoints")
    require(len({mapping[k]["measurements_sha256"] for k in KEYS}) == 1,
            "different D4 through D7 counters")
    require(sum(r["cell"] == "OR5x2" for r in paths["drain4"]) == 15, "lookup tree")
    def details(k):
        return [dict(r, processor="") for r in paths[k]]
    require(len(paths["drain5"]) == 11 and details("drain5") == details("drain6"),
            "issue arcs")
    require(details("drain6") != details("drain"), "D7 sensitivity")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="parent of drain4, drain5, drain6 and drain")
    root = parser.parse_args().root
    data = [row for k in KEYS for row in extract(root / k)]
    maps = {k: json.loads((root / k / "receipt.json").read_text())["mapped_tt"] for k in KEYS}
    with (Path(__file__).resolve().parent / "replay" / "mapping.csv").open() as source:
        reference = {r["processor"]: r for r in csv.DictReader(source)}
    for k, point in maps.items():
        require(" -> ".join(point["r2r_path"]) == reference[k]["r2r_path"] and
                point["netlist_sha256"] == reference[k]["netlist_sha256"], "different run")
    check(data, reference)
    writer = csv.DictWriter(sys.stdout, fieldnames=data[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
