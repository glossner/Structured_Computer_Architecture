#!/usr/bin/env bash
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$W/probe" "$W/bin"
obj="$SIM/build/drain_obj"
sed -e '/^int main/i#include "probe.hpp"' -e '/^    retired += n;/i\    obs.sample(cpu,cycle,n,slots);' -e '/^      cpu.final();/i\      obs.finish();' "$SIM/issue_sim.cpp" > "$W/probe/probe.cpp"
c++ -O3 -std=c++17 -DISSUE_WIDTH=4 -DSPECULATIVE -DREGISTERED_RECOVERY -I"$SIM" -I"$obj" -I/usr/share/verilator/include -I/usr/share/verilator/include/vltstd -I"$D" "$W/probe/probe.cpp" "$obj"/{elf_loader.o,memory.o,verilated.o,verilated_threads.o,VScalar__ALL.a} -pthread -latomic -o "$W/bin/probe"
c++ -std=c++17 -O3 "$D/ilp.cpp" -o "$W/bin/ilp"
c++ -std=c++17 -O3 "$D/check.cpp" -o "$W/bin/check"
python3 "$D/test_schedule.py" "$W/bin/ilp"
