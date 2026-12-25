"""Archive compact counters and digests from the checked local runs."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re

CORES = ("mulflow flow64 pair64 paced pstack pahead ptag plink pqueue ptwin pslice "
         "pburst pfinish carry64 launch64 pulse64 surge64").split()
NEW = CORES[-4:]
SELECTED = "pulse64"
HERE = Path(__file__).resolve().parent


def read(path, sep=","):
    with path.open() as f:
        return list(csv.DictReader(f, delimiter=sep))


def save(path, data):
    if not data or any(r.keys() != data[0].keys() for r in data):
        raise ValueError(path)
    with path.open("w") as f:
        w = csv.DictWriter(f, data[0], lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def counts(path):
    return {k:int(v) for k, v in re.findall(r"(\w+)=(\d+)", path.read_text())}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def span(folder, core, row):
    # The input digest fixes the setup of 16 or four instructions.
    first = 0x80000000 + (64 if row['name'].startswith("fir") else 16)
    end = first + int(row['kernel_retired']) * 4
    events = read(folder / 'grant.txt', ' ')
    stats = counts(folder / 'log')
    if (stats['result'] != 1 or stats['cycles'] != int(row['cycles']) or
            stats['retired'] != int(row['program_retired']) or
            digest(folder / 'rtl.raw') != row['trace_sha256'] or
            digest(folder / 'code.bin') != row['image_sha256']):
        raise ValueError((folder, "product stream"))
    extra = dict(linked=stats.get("linkedRetired", 0), whole_prf=stats["prfFull"])
    for name, col in [('issue', 'issue_pcs'), ('retire', 'retire_pcs')]:
        by_pc = [(int(pc,16), int(e['cycle'])) for e in events for pc in e[col].split(',')
                 if pc and pc != '-' and first <= int(pc,16) < end]
        if sorted(pc for pc, _ in by_pc) != list(range(first, end, 4)):
            raise ValueError((core,row['name'],col))
        hist = Counter(t for _, t in by_pc)
        lo, hi = min(hist), max(hist)
        extra[name + "_first"], extra[name + "_last"] = lo, hi
        bins = Counter(hist[t] for t in range(lo, hi+1))
        extra.update({name+str(i):bins[i] for i in range(5)})
        if name == 'retire':
            extra['rob_block'] = (sum(int(e['rob_block']) for e in events if lo <= int(e['cycle']) <= hi)
                                  if 'rob_block' in events[0] else '')
    return dict(core=core, **row, **extra)


def gu(root, case):
    d = root / "cm" / SELECTED / case
    row = json.loads((d/'verified.json').read_text())
    log, timed = counts(d/'rtl.log'), counts(d/'meter')
    if (log['result'] != 1 or log['cycles'] != row['total'] or not timed
            or any(row[k] != v for k,v in timed.items())):
        raise ValueError("inconsistent timer")
    fields = read(HERE.parent/'ports/observed.csv')[0]
    detail = {k:log[k.removeprefix("whole_")] for k in fields if k.startswith("whole_")}
    if any(k.startswith("ram") and v != log[k] for k,v in row.items()):
        raise ValueError("inconsistent early loads")
    return {k:(detail[k] if k in detail else row[k]) for k in fields}


def main(root, dest):
    dest.mkdir(parents=True, exist_ok=True)
    products, fir, ports, probes, memory, clocks, beats = [], [], [], [], [], [], []
    for core in CORES:
        d = root / 'run' / core
        for row in read(d/'products/products.csv'):
            products.append(span(d/'products'/row['name'], core, row))
        for row in read(d/'fir/fir.csv'):
            trace = d/'fir'/core/row['opt']/'rtl.raw'
            log = counts(trace.with_name("rtl.log"))
            if (digest(trace) != row["trace"] or log["result"] != 1
                    or log["cycles"] != int(row["cycles"])):
                raise ValueError((core, row["opt"], "filter stream"))
            fir.append(dict(**row, whole_retired=log["retired"]))
        if core not in NEW:
            continue
        ports += read(d/'fir/ports.csv')
        timing, = read(root/f'{core}-clock.csv')
        manifest = root/'mapped'/core/'rtl.sha256'
        if (digest(manifest) != timing['rtl_manifest_sha256'] or
                digest(root/'mapped'/core/'netlist.v') != timing['netlist_sha256'] or
                manifest.read_bytes() != (root/'checks'/f'{core}.rtl').read_bytes()):
            raise ValueError((core, "wrong timing run"))
        clocks.append(timing)
        memory += read(root/'micro'/core/'micro.csv')
        for trial in ("cumulative", "isolated"):
            prefix = root/'probes'/core/trial
            probes += [dict(test=trial, **r) for r in read(prefix.with_suffix(".csv"))]
            for wait in (0,6,19):
                name = f"{prefix}.{core}.{wait}"
                e = read(Path(name+".exec"), " ")
                stats = counts(Path(name+".log"))
                same = sum(int(t["primary"]) & int(t["secondary"]) & 1 for t in e)
                if same != stats["simultaneous"]:
                    raise ValueError(name)
                keys = "retired offers2 served2 simultaneous duringWait earlyUsed rasHit".split()
                beats.append(dict(core=core, test=trial, wait=wait,
                                  address=sum(int(t["address_parts"]) for t in e),
                                  data=sum(int(t["data_parts"]) for t in e),
                                  **{k:stats[k] for k in keys}))
    for name, rows in (("products",products),("fir",fir),("ports",ports),("probes",probes),
                       ("responses",beats),("memory",memory),("timing",clocks),
                       ("integer",read(root/'addi/integer.csv')),
                       ("observed",[gu(root,c) for c in ("gzu","gzu-validation")])):
        save(dest / (name + '.csv'), rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    main(args.root, args.destination)
