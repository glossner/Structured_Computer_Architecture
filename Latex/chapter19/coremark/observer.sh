#!/usr/bin/env bash
set -euo pipefail
study=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$W/bin"
sed -e '/^int main/i#include "meter.hpp"' \
    -e '/^    retired += n;/i\    meter.sample(cpu,cycle,retired,n,slots);' \
    -e '/^      cpu.final();/i\      meter.finish();' \
    "$SIM/issue_sim.cpp" > "$W/observer.cpp"
for core in "$@"; do
  obj="$SIM/build/$core"_obj
  if [[ $core == tag && ${TAG_ZMMUL:-0} == 1 ]]; then obj="$SIM/build/tagz_obj"; fi
  flags=(-DISSUE_WIDTH=4 -DSPECULATIVE -DREGISTERED_RECOVERY)
  if [[ $core == pstack || $core == pahead || $core == ptag || $core == plink || $core == pqueue || $core == pslice || $core == pburst || $core == pfinish || $core == ptwin ]]; then
    flags+=(-DD7_LSU -DD7_BTB -DD7_RAS -DD7_STACK_ONLY)
    if [[ $core != pstack ]]; then flags+=(-DD7_AHEAD); fi
  fi
  if [[ $core == pslice || $core == pburst || $core == pfinish || $core == ptwin ]]; then flags+=(-DD7_TWO_LOADS); fi
  case "$core" in
    carry64|launch64|pulse64|surge64)
      flags+=(-DD7_LSU -DD7_BTB -DD7_RAS -DD7_STACK_ONLY -DD7_AHEAD -DD7_TWO_LOADS -DD7_ROB_ROWS=16)
      ;;
  esac
  if [[ $core == rapid || $core == swift || $core == paced ]]; then flags+=(-DD7_LSU); fi
  if [[ $core == tag || $core == scout ]]; then flags+=(-DD7_BTB -DD7_RAS -DD7_STACK_ONLY -DD7_AHEAD); fi
  if [[ $core == scout ]]; then flags+=(-DD7_PROBE -DD7_BLOCKS); fi
  c++ -O3 -std=c++17 "${flags[@]}" -I"$SIM" -I"$obj" -I/usr/share/verilator/include \
    -I/usr/share/verilator/include/vltstd -I"$study" "$W/observer.cpp" \
    "$obj"/{elf_loader.o,memory.o,verilated.o,verilated_threads.o,VScalar__ALL.a} \
    -pthread -latomic -o "$W/bin/$core"
done
