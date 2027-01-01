#!/usr/bin/env bash
# Usage: verify.sh GENERATED FIRST_NETLIST REPLAY_NETLIST WORK
set -euo pipefail
: "${ASAP7_LIB:?Set the 126-cell ASAP7 RVT TT Liberty file}"
test "$#" = 4
here=$(cd "$(dirname "$0")" && pwd)
sv=$(realpath "$1")
first=$(realpath "$2")
fresh=$(realpath "$3")
mkdir "$4"
work=$(realpath "$4")
mkdir "$work/rtl"
python3 -B - "$here" "$sv" "$first" "$fresh" "$ASAP7_LIB" <<'PY'
import hashlib, json, sys
from pathlib import Path
root, sv, first, fresh, lib = map(Path,sys.argv[1:])
def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def check(a, b, name):
    if a != b:
        raise ValueError(name)
pins = json.loads((root / "witness.json").read_bytes())["pairs"]["short"]
tools = json.loads((root.parent / "pins.json").read_bytes())["mapped_inputs"]
check(sha(lib), tools["liberty"], "Liberty")
check(sha(first), pins["original"]["netlist"], "Original gates")
check(sha(fresh), pins["new"]["netlist"], "Replay gates")
manifest = "".join(f"{sha(p)}  {p.name}\n" for p in sorted(sv.glob("*.sv")))
check(hashlib.sha256(manifest.encode()).hexdigest(), pins["new"]["rtl"], "Cairn10 RTL")
PY
python3 -B "$here/stimulus.py" "$work/rtl"
(
  cd "$sv"
  verilator --cc --top-module InletShort -Wno-fatal --assert \
    --exe "$here/drive.cpp" --Mdir "$work/obj" --build -j 2 \
    -CFLAGS "-O1" InletShort.sv -y .
)
"$work/obj/VInletShort" < "$work/rtl/ports.txt" > "$work/rtl/reference.txt"
for kind in first fresh; do
    net="$first"
    if [[ "$kind" == fresh ]]; then net="$fresh"; fi
    mkdir "$work/$kind"
    (
        cd "$work/$kind"
        yosys -QT -p "
          read_liberty -ignore_miss_dir -ignore_miss_func -ignore_miss_data_latch \"$ASAP7_LIB\"
          read_verilog \"$net\"
          hierarchy -check -top InletShort
          flatten
          opt_clean -purge
          check -assert
          select -assert-none t:\$adff t:\$dffe t:\$dlatch
          simplemap
          aigmap
          stat
          write_aiger -ascii -symbols -map ports.txt c.aag
        " > build.log 2>&1
    )
done
python3 -B "$here/check.py" "$work"
