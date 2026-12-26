#!/usr/bin/env bash
# Bounded diagnostic only. Finish on the first edge reaching 600,000 records.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
: "${SIM:?set SIM to KryptoNyte/tests/sim}" "${W:?set W to the GU output folder}"
include=${VERILATOR_INCLUDE:-/usr/share/verilator/include}
mkdir -p "$W/bin"
for core in "$@"; do
  case "$core" in
    harp64) opt=(-DPREFIX_LINEAGE) ;;
    turn64|flight64) opt=() ;;
    span64) opt=(-DD7_LOGIC_LINK) ;;
    *) echo "Unknown prefix core $core" >&2; exit 2 ;;
  esac
  size=${core//[!0-9]/}
  obj="$SIM/build/${core}_obj"
  sed -e '/^int main/i#include "meter.hpp"' \
      -e '/^    retired += n;/i\    meter.sample(cpu,cycle,retired,n,slots); if (retired+n >= 600000) { meter.last=cycle; meter.end=retired+n; meter.finish(); std::cout.flush(); return 0; }' \
      -e '/^      cpu.final();/i\      meter.finish();' \
      "$SIM/issue_sim.cpp" > "$W/$core.cpp"
  c++ -O3 -std=c++17 -DISSUE_WIDTH=4 -DSPECULATIVE \
      -DD7_LSU -DD7_PACKED -DD7_TWO_LOADS \
      "${opt[@]}" -DROB_SIZE="$size" -I"$SIM" -I"$obj" -I"$include" -I"$include/vltstd" \
      -I"$here" "$W/$core.cpp" \
      "$obj"/{elf_loader.o,memory.o,verilated.o,verilated_threads.o,VScalar__ALL.a} \
      -pthread -latomic -o "$W/bin/$core"
done
