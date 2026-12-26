#!/usr/bin/env bash
# Link the existing Verilator objects against a metered driver. Never modify
# the design or change the clock count to produce the by-PC breakdown.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
: "${SIM:?set SIM to KryptoNyte/tests/sim}" "${W:?set W to the GU output folder}"
include=${VERILATOR_INCLUDE:-/usr/share/verilator/include}
mkdir -p "$W/bin"
for core in "$@"; do
  opt=()
  opt=(-DD7_LOGIC_LINK)
  if [[ $core != span64 ]];then opt+=(-DD7_SCOUT_FETCH); fi
  if [[ $core == knot64 ]];then opt+=(-DD7_CHAIN); fi
  size=${core//[!0-9]/}
  obj="$SIM/build/${core}_obj"
  sed -e '/^int main/i#include "meter.hpp"' \
      -e '/^    retired += n;/i\    meter.sample(cpu,cycle,retired,n,slots);' \
      -e '/^      cpu.final();/i\      meter.finish();' \
      "$SIM/issue_sim.cpp" > "$W/$core.cpp"
  c++ -O3 -std=c++17 -DISSUE_WIDTH=4 -DSPECULATIVE \
      -DD7_LSU -DD7_PACKED -DD7_TWO_LOADS \
      "${opt[@]}" -DROB_SIZE="$size" -I"$SIM" -I"$obj" -I"$include" -I"$include/vltstd" \
      -I"$here" "$W/$core.cpp" \
      "$obj"/{elf_loader.o,memory.o,verilated.o,verilated_threads.o,VScalar__ALL.a} \
      -pthread -latomic -o "$W/bin/$core"
done
