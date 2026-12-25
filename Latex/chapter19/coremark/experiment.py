"""Run individual 100-iteration studies or recheck and collect a completed study."""

import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys

import build
import reference

W = build.W
CASES = [*build.BUILDS, "scout", "czu-validation", "gzu-validation"]
ALL = [*build.BUILDS, *(key + "-validation" for key in build.BUILDS)]


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def counts(s):
    return {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", s)}


def load(d, name):
    return json.loads((d / name).read_text())


def verify_ref(key):
    d = W / key
    r = load(d, "ref.json")
    a = load(d, "build.json")
    assert (r["size"], r["Iterations"]) == (666, 100)
    assert tuple(r[k] for k in reference.CRCS) == reference.GOLD[
        "validation" if key.endswith("-validation") else "performance"]
    assert digest(d / "code.bin") == a["image"]
    assert (d / "spike.raw").stat().st_size == 28 * r["retired"]
    return dict(key=key, image=a["image"], text=a["text"], arch=a["arch"],
                version=a["version"], flags=a["flags"], **{k: r[k] for k in
                ("retired", "begin", "end", *reference.CRCS)})


def run_rtl(key):
    d = W / key
    if key == "scout":
        d.mkdir(exist_ok=True)
        for name in ("code.bin", "code.elf", "spike.raw", "ref.json"):
            if not (d / name).is_symlink():
                (d / name).symlink_to(W / "ci3" / name)
            assert (d / name).samefile(W / "ci3" / name)
        (d / "build.json").write_text(json.dumps({**load(W / "ci3", "build.json"), "core": "scout"}))
    a = load(d, "build.json")
    env = dict(os.environ, D7_CALL_COUNTS="1", TIMER_BEGIN=str(a["start_time"]),
               TIMER_END=str(a["stop_time"]), METER=str(d / "meter"))
    env.pop("D7_NO_PEEK", None)
    with (d / "rtl.raw").open("wb") as out:
        sp.run([W / "bin" / a["core"], "--bin", d / "code.bin", "--tohost", "2147745792",
                "--max-cycles", "310000000", "--log", d / "rtl.log"], env=env, stdout=out, check=True)


def check_rtl(key):
    d = W / key
    r = verify_ref(key)
    a = load(d, "build.json")
    data = counts((d / "rtl.log").read_text())
    m = counts((d / "meter").read_text())
    assert data["result"] == 1 and data["retired"] == r["retired"]
    assert (m["begin"], m["end"]) == (r["begin"], r["end"])
    n, c = m["end"] - m["begin"], m["last"] - m["first"] + 1
    assert 0 < n <= 4*c and m["last"] <= data["cycles"]
    for field, count in [("retire", n), ("issue", m["grants"])]:
        hist = [m[field + str(i)] for i in range(5)]
        assert sum(hist) == c and sum(i*h for i,h in enumerate(hist)) == count
    assert m["retire0"] == sum(m["idle" + str(i)] for i in range(6))
    assert m["issue0"] == m["noPending"] + m["none"]
    # Every load (even a locally forwarded one) or store ends its retirement
    # prefix. A forwarded load has no external valid. The simulator also
    # counts forwards in setup and exit, so this is an upper bound.
    assert m["memEnd"] == m["loads"] + m["stores"]
    assert -m["split"] <= m["memEnd"] - m["access"] <= data["forwarded"]
    assert (d / "rtl.raw").stat().st_size == nbytes(r)
    with (d / "code.elf").open("rb") as f:
        table = build.ELFFile(f).get_section_by_name(".symtab")
        helper, = table.get_symbol_by_name("__mulsi3")
        addr, size = helper["st_value"], helper["st_size"]
    interval = [str(v) for v in (r["begin"], r["end"], addr, addr + size)]
    matched = counts(sp.check_output([W / "reference", "compare", d / "spike.raw",
                                      d / "rtl.raw", *interval], text=True))
    assert matched.pop("matched") == r["retired"]
    assert 0 <= matched["mulEntries"] <= matched["mulWords"] <= n
    return dict(key=key, core=a["core"], image=r["image"], trace=digest(d / "rtl.raw"),
                total=data["cycles"], retired=n, cycles=c, forwardedTotal=data["forwarded"],
                **matched, **m)


def nbytes(r):
    return r["retired"] * 28


def schedule(key, rerun=True):
    d = W / key
    r = verify_ref(key)
    if rerun:
        result = sp.check_output([W / "schedule", d / "spike.raw", str(r["begin"]),
                                  str(r["end"]), "2" if key.startswith("ci") else "4"], text=True)
        (d / "model").write_text(result)
    m = counts((d / "model").read_text())
    assert m["roi"] == r["end"] - r["begin"]
    return dict(key=key, **m)


def store(name, rows):
    with (W / name).open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled")
    if len(sys.argv) < 2 or (sys.argv[1] == "collect" and len(sys.argv) != 2):
        raise SystemExit("rtl | model | check <keys...> or collect")
    for key in sys.argv[2:]:
        if sys.argv[1] == "rtl":
            run_rtl(key)
        elif sys.argv[1] == "model":
            print(schedule(key), flush=True)
            continue
        elif sys.argv[1] != "check":
            raise SystemExit("rtl | model | check | collect")
        row = check_rtl(key)
        print(json.dumps(row), flush=True)
    if sys.argv[1:] == ["collect"]:
        store("references.csv", [verify_ref(k) for k in ALL])
        store("observed.csv", [check_rtl(k) for k in CASES])
        store("schedules.csv", [schedule(k, rerun=False) for k in build.BUILDS])
