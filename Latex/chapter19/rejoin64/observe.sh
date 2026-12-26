#!/usr/bin/env bash
# Link the existing Verilator objects against a metered driver. Never modify
# the design or change the clock count to produce the by-PC breakdown.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
: "${SIM:?set SIM to KryptoNyte/tests/sim}" "${W:?set W to the GU output folder}"
include=${VERILATOR_INCLUDE:-/usr/share/verilator/include}
mkdir -p "$W/bin"
for core in "$@"; do
  extra=()
  case "$core" in
    weave64|chain64|reach64|bridge64|shelter64|pivot64) extra+=(-DD7_CHECKPOINT -DD7_SPLICE);;
    splice64) extra+=(-DD7_SPLICE);;
    rejoin64) extra+=(-DD7_CHECKPOINT);;
  esac
  obj="$SIM/build/${core}_obj"
  sed -e '/^int main/i#include "meter.hpp"\n#include "detail.hpp"' \
      -e '/^    retired += n;/i\    meter.sample(cpu,cycle,retired,n,slots);detail.take(cpu,cycle,n,slots);' \
      -e '/^      cpu.final();/i\      meter.finish();detail.finish();' \
      "$SIM/issue_sim.cpp" > "$W/$core.cpp"
  c++ "${extra[@]}" -O3 -std=c++17 -DISSUE_WIDTH=4 -DSPECULATIVE -DREGISTERED_RECOVERY \
      -DD7_LSU -DD7_BTB -DD7_RAS -DD7_STACK_ONLY -DD7_AHEAD -DD7_TWO_LOADS \
      -DD7_ROB_ROWS=16 -I"$SIM" -I"$obj" -I"$include" -I"$include/vltstd" \
      -I"$here" "$W/$core.cpp" \
      "$obj"/{elf_loader.o,memory.o,verilated.o,verilated_threads.o,VScalar__ALL.a} \
      -pthread -latomic -o "$W/bin/$core"
done
