"""Compare a reproduced KryptoNyte product study with the recorded inputs."""
from argparse import ArgumentParser
import csv
from io import StringIO
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def compare(name, data):
    if (HERE / name).read_bytes() != data:
        raise ValueError("Different evidence in " + name)
    print(name, "OK")


def control(name, data):
    """Recheck an earlier run against its unchanged rows in a larger table."""
    old = [r for r in rows(HERE / name)
           if r.get("design", r.get("name")) not in ("flow64","pair64")
           and r.get("name") not in ("flow64", "pair64")]
    if encode(old) != data:
        raise ValueError("Different earlier evidence in " + name)
    print(name, "32-slot controls OK")


def rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def encode(records):
    output = StringIO()
    writer = csv.DictWriter(output, list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return output.getvalue().encode()


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("shared", "local", "flow", "pair"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--shared-products", type=Path)
    parser.add_argument("--local-report", type=Path)
    parser.add_argument("--window", type=Path,
                        help="include Flow64 and Pair64 from the window lab")
    args = parser.parse_args()
    one = args.shared_products or args.shared/"products"
    report = args.local_report or args.shared/"comparison"
    pair = args.pair/"comparison"
    compare("shared.csv", (args.shared/"complete-programs.csv").read_bytes())
    compare("one-micro.csv", (one/"products.csv").read_bytes())
    compare("local.csv", (args.local/"3/z/runs.csv").read_bytes())
    for case in ("flow", "pair"):
        compare("flow/"+case+".csv", (getattr(args,case)/"z/runs.csv").read_bytes())
    for item in ("micro", "pilots", "stages", "time", "totals"):
        compare(item+".csv", (report/(item+".csv")).read_bytes())
    for item in ("micro", "timing", "stages", "time", "totals"):
        control("flow/"+item+".csv", (pair/(item+".csv")).read_bytes())
    compare("flow/pairs.csv", (args.flow/"pairs.csv").read_bytes())
    for item in ("cadence", "filter"):
        control("flow/"+item+".csv", (args.pair/"cadence"/(item+".csv")).read_bytes())
    clocks = rows(report/"timing.csv")
    expanded = rows(pair/"timing.csv")
    for label, name in (("flow","mulflow"), ("pair","muladd")):
        row, = (r for r in expanded if r["name"]==name)
        clocks.append({k:label if k=="design" else row[k] for k in clocks[0]})
    control("timing.csv",encode(clocks))
    archive = []
    for core, tag, root in (("d7mul","one",args.shared), ("mul4a","lane1",args.local/"1/z"),
                            ("mul4b","lane2",args.local/"2/z"), ("mul4","lane3",args.local/"3/z"),
                            ("mulflow","flow",args.flow/"z"), ("muladd","pair",args.pair/"z")):
        receipt = "verified.json" if tag=="one" else "matched.json"
        r = json.loads((root/"archive/dsp/z"/receipt).read_text())
        archive.append(dict(core=core,design=tag,**r))
    control("archive.csv",encode(archive))
    if not args.window:
        print("Earlier study verified. Supply --window for the 64-entry comparison.")
        return
    w = args.window
    for item in ("micro", "timing", "stages", "time", "totals"):
        compare("flow/"+item+".csv", (w/"comparison"/(item+".csv")).read_bytes())
    ext = rows(w/"comparison/timing.csv")
    for key, folder in (("flow64", w/"flow"), ("pair64", w/"pair")):
        compare("flow/"+key+".csv", (folder/"z/runs.csv").read_bytes())
        row, = (r for r in ext if r["name"] == key)
        clocks.append({k:key if k=="design" else row[k] for k in clocks[0]})
        r = json.loads((folder/"z/archive/dsp/z/matched.json").read_text())
        archive.append(dict(core=key,design=key,**r))
    compare("timing.csv",encode(clocks))
    compare("archive.csv",encode(archive))
    compare("flow/cadence.csv",encode(rows(args.pair/"cadence/cadence.csv") +
                                      rows(w/"cadence/cadence.csv")))
    compare("flow/filter.csv",(w/"cadence/filter.csv").read_bytes())
    for name in ("profiles.csv", "histograms.csv"):
        compare("window/"+name,(w/"probe"/name).read_bytes())
    compare("window/select.csv",(w/"selection/select.csv").read_bytes())


if __name__ == "__main__":
    main()
