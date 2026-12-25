"""Stream architectural effects from Spike, including both sides of the timed interval."""
import json
import re
import os
from pathlib import Path
import subprocess
import sys

W = Path(os.environ["W"])
GOLD = dict(performance=(0xe9f5, 0xe714, 0x1fd7, 0x8e3a, 0x988c),
            validation=(0x18f2, 0xe3c1, 0x0747, 0x8d84, 0x844d))
CRCS = ("seedcrc", "crclist", "crcmatrix", "crcstate", "crcfinal")


def ref(key):
    d = W / key
    a = json.loads((d / "build.json").read_text())
    cmd = d / "ref.cmd"
    cmd.write_text("until pc 0 80000000\nreg 0 minstret\nwhile mem 80040000 0\n"
                   "mem 80040000\nreg 0 minstret\nquit\n")
    raw, log = d / "spike.raw", d / "spike.log"
    with log.open("w") as f:
        with subprocess.Popen(["timeout", "600", "spike", "--isa="+a["arch"]+"_zicclsm",
                               "-m0x80000000:0x400000", "--log-commits", "--log=/dev/stdout",
                               "-d", f"--debug-cmd={cmd}", d / "code.elf"],
                              stdout=subprocess.PIPE, stderr=f) as p:
            try:
                out = subprocess.check_output([W / "reference", "convert", d / "code.bin",
                                               raw, str(a["ee_printf"]), str(a["start_time"]),
                                               str(a["stop_time"])], stdin=p.stdout, text=True)
            finally:
                p.stdout.close()
            assert not p.wait()
    stats = {k:int(v) for k,v in re.findall(r"(\w+)=(\d+)",out)}
    before, result, after = [int(x,16) for x in re.findall("^0x[0-9a-f]+$",log.read_text(),re.M)]
    assert (before, result, after-before) == (stats["skipped"], 1, stats["retired"])
    assert raw.stat().st_size == 28*stats["retired"] and (stats["size"], stats["Iterations"]) == (666, 100)
    assert tuple(stats[k] for k in CRCS) == GOLD["validation" if key.endswith("-validation") else "performance"], stats
    (d / "ref.json").write_text(json.dumps(stats,indent=2)+"\n")
    print(key, out.strip(), flush=True)


if __name__ == "__main__":
    for k in sys.argv[1:]:
        ref(k)
