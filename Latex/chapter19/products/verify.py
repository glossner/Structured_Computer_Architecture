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
        compare("flow/"+item+".csv", (pair/(item+".csv")).read_bytes())
    compare("flow/pairs.csv", (args.flow/"pairs.csv").read_bytes())
    for item in ("cadence", "filter"):
        compare("flow/"+item+".csv", (args.pair/"cadence"/(item+".csv")).read_bytes())
    clocks = rows(report/"timing.csv")
    expanded = rows(pair/"timing.csv")
    for label, name in (("flow","mulflow"), ("pair","muladd")):
        row, = (r for r in expanded if r["name"]==name)
        clocks.append({k:label if k=="design" else row[k] for k in clocks[0]})
    compare("timing.csv",encode(clocks))
    archive = []
    for core, tag, root in (("d7mul","one",args.shared), ("mul4a","lane1",args.local/"1/z"),
                            ("mul4b","lane2",args.local/"2/z"), ("mul4","lane3",args.local/"3/z"),
                            ("mulflow","flow",args.flow/"z"), ("muladd","pair",args.pair/"z")):
        receipt = "verified.json" if tag=="one" else "matched.json"
        r = json.loads((root/"archive/dsp/z"/receipt).read_text())
        archive.append(dict(core=core,design=tag,**r))
    compare("archive.csv",encode(archive))


if __name__ == "__main__":
    main()
