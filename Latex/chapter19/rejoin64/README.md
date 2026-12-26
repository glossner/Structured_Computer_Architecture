# Recover earlier or retire across groups?

Chapter 19 v1.30.0 continues [Spark64](../stride64/README.md) at
[627722b](https://github.com/Ypologist/KryptoNyte/commit/627722b7df31a523f7b3478923d930c089bce037).
See the [Chisel boundaries and directed tests](https://github.com/Ypologist/KryptoNyte/blob/b930d500394c13a91ff25b5a19acae895ca4b662/tests/sim/issue_study/lsu/REJOIN64.md).
The introductory RISC-V release pin is independent of these experiments.

## Read the experiment in dependency order

[manifest.csv](manifest.csv) lists the parent, changes, generation revision
and acceptance-test head. The branch sequence includes controls. Select
the stated parent to measure one effect. Each row keeps Spark's four
banks, 64-slot ROB, 112 physical names, streaming row turnover, four
bypassed four-stage multipliers, single-clock integer recurrence, local
history, eight-deep return stack, early steering, two read paths and
separate eight-store queue. None changes the ISA or compiler.

| Setting | Compare to | Question |
|---|---|---|
| Rejoin64 | Spark64 | Can a single conditional repair speculative state before it retires? |
| Splice64 | Spark64 | Does borrowing a ready prefix free the next row? |
| Weave64 | Rejoin64 | Does checkpoint recovery change the answer? |
| Chain64 | Weave64 | Is provisional load-to-integer wakeup worth its added path? |
| Reach64 | Weave64 | Can the successor follow an acknowledged access immediately? |
| Bridge64 | Reach64 | Does fetching a predicted target a clock earlier reduce the timer? |
| Shelter64 | Bridge64 | What happens if the second read path takes a singleton? |
| Pivot64 | Shelter64 | Can the demand test move before the snapshot without altering a beat? |

The file [revisions.csv](revisions.csv) identifies every reviewed change
and the merge with the identical tree. Early elaboration failed when
Reach's guard read a derived Scala value before initialization, and when
Shelter counted the bits of a register before width inference. The fixes
move the guard below initialization and explicitly count four lane bits.
Neither failing elaboration produced a performance measurement.

## Records and definitions

* [observed.csv](observed.csv) covers both 100-iteration RV32I + Zmmul GU
  inputs from [the original study](../coremark/README.md), GCC 14.2,
  `-O3 -funroll-loops`. Check the complete stream against Spike and the
  archived digest. Compare all five CRCs with native execution. The
  final CRC is 988c for performance and 844d for validation. These short
  runs do not qualify for a CoreMark score. The timer begins at the first
  instruction after returning from start_time and includes the stop_time
  call. The edge count includes both boundary clocks. The instruction
  count includes just the timed slots on those edges.
* [events.csv](events.csv) separates timed crossing clocks, borrowed
  instructions, paired row releases and committed corrections from
  whole-run repair attempts, surviving and late misses. A correction
  may itself be squashed. Idle bucket 0 starts after a surviving miss.
  Buckets 1 through 5 denote a discarded snapshot, no live head, pending
  head, issued incomplete head and completed head. Use this priority.
* [issue.csv](issue.csv), [functions.csv](functions.csv) and
  [hot.csv](hot.csv) cover performance only. Count every attempt,
  including wrong paths and split stores. Classify each unused issue
  slot once in redirect, vacant, unavailable, denied order. Separately,
  charge an empty retirement run to the next retiring PC. Grant gaps
  refer to each producer and final consumer grant. Instruction identity
  includes row, lane and PC. Keep the original
  [hot PC selection](../stride64/README.md).
* [products.csv](products.csv), [integer.csv](integer.csv),
  [fir.csv](fir.csv), [ports.csv](ports.csv) and
  [intervals.csv](intervals.csv) preserve kernel and whole-program
  observations. A shared FIR entry or exit edge changes the slot
  attribution. The C interval remains caller-exclusive and return-inclusive.
  [probes.csv](probes.csv) and [memory.csv](memory.csv) include the
  isolated and combined dependency, delay and memory tests.
* [timing.csv](timing.csv) uses Yosys 0.52 and OpenSTA 3.1.0 at ASAP7
  RVT TT, 0.70 V, 25 C, 2 fF, 50 ps transition, zero I/O delays and
  a 1,000 ps trial clock. [times.csv](times.csv) multiplies actual
  cycles by the mapped register period and supplies separate all-path
  estimates. All times in the file are milliseconds. Memory array delay,
  the asynchronous instruction read loop, physical clock and routed
  interconnect lie outside the experiment.

## Reproduction

Run the checks from the book root. No benchmark distribution is needed.

```sh
python3 -B RTL/Chisel/scripts/check_kryptonyte_snapshot.py
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

For a fresh run follow the [Spark64 setup](../stride64/README.md).
Set absolute paths K (integrated KryptoNyte), B (book), R (empty
scratch), GU (original builds, Spike files and comparator), IMAGES (C
filters), and ASAP7_LIB. The following Bash example runs one preset.
Use an isolated checkout for each historical revision when matching
internal net names. Keep the check and generator revisions distinct.
Do not use a failed or partial run as evidence.

```sh
set -eo pipefail
cd "$K"
export SIM="$K/tests/sim" CH="$B/Latex/chapter19" W="$R/cm"
export ASAP7_OUT="$R/mapped"
D="$CH/rejoin64"
L="$SIM/issue_study/lsu"
Z="$SIM/issue_study/d7mul"
mkdir -p "$R"/{bin,profile,checks}
riscv64-unknown-elf-nm -n "$GU/gzu/code.elf" >"$R/profile/gu.nm"
c++ -std=c++17 -O3 "$Z/check.cpp" -o "$R/check"
c=pivot64
bash tests/sim/check_window.sh "$c"
ln -s "$SIM/build/$c"_sim "$R/bin/$c"
LSU_OUT="$R/micro/$c" bash "$L/fixtures.sh" "$c"
LSU_OUT="$R/probes/$c" bash "$L/cumulative.sh" "$c"
python3 -B "$CH/carry64/integer.py" "$SIM" "$R/alu/$c" "$R/bin/$c"
python3 -B "$Z/products.py" "$R/bin/$c" "$R/check" "$R/run/$c/products" --units 4
python3 -B "$L/fir.py" --adjacent --observe "$CH/products/flow/flow.csv" "$IMAGES" "$R/run/$c/fir" "$R/bin/$c"
bash "$D/observe.sh" "$c"
for k in gzu gzu-validation; do
  python3 -B "$CH/lsu/coremark.py" "$GU" "$W" "$c" "$k" --sim "$W/bin/$c" --stream
done
```

Each check_window run includes the sbt generator, directed tests,
Verilator lint and the 40 base and four multiply ELFs against Spike
with and without memory waits. For the filter call, check the complete
retirement files in `$R/run/$c/fir/$c/{o1,o3}` against the matching
Spike logs using `tests/riscof/issue_trace.py`. Preserve all 1,024
output comparisons. Run the following from the same shell to regenerate
a mapping at its exact measured source.

```sh
rev=$(awk -F, -v c="$c" '$1==c {print $2}' "$D/manifest.csv")
work="$R/elaboration-$c"
git worktree add --detach "$work" "$rev"
(cd "$work/rtl/DeepNyte/rv32i" && KRYPTONYTE_REPO_ROOT="$work" sbt "runMain scabook.riscv.GenerateDeep $c")
rtl="$work/rtl/DeepNyte/rv32i/generated/$c"
(cd "$CH" && python3 -B -m rejoin64.regeneration "$c" "$rtl" "$K/rtl/DeepNyte/rv32i/generated/$c")
bash physical_design/asap7/map.sh "$c" RiscvSpeculative "$rtl"
bash physical_design/asap7/sta.sh "$ASAP7_OUT/$c"
python3 -B "$CH/lsu/timing.py" "$K" "$ASAP7_LIB" "$ASAP7_OUT" "$R/$c-clock.csv" --cores "$c"
```

[regeneration.csv](regeneration.csv) compares the full file manifests.
All files match byte for byte except the main module in Spark64 and
Rejoin64. Its token streams differ only by bijective substitutions of 12
and 10 internal names respectively. Such changes can affect mapping.
Retain the original netlist and RTL hashes. [collect.py](collect.py)
expects a full checked receipt directory, including zero exit codes for
gates, GU, FIR, mapping and ADDI, the gate RTL manifests and both SHAs.

## Test what the hardware would have to change

[The lower bound](floor.cpp) gives away the first window, ignores
aliasing, contention and front-end delay, then enforces earliest
possible credit, true data, latency, width and store constraints.
[The schedule](schedule.cpp) instead admits, issues and retires the
recorded path greedily. Conditional and load consumers can use a load
after two clocks. Ordinary consumers take five unless explicitly
varied. A product needs five. A store cannot supply a byte until two
clocks after issuing with both operands. A younger load waits on the
last writer of each overlapping byte. Older readers and younger
stores retain program-order memory visibility because speculative
store issue computes an address and data only. The model has perfect
addresses, unbounded physical names and no recovery cost.

Supply codes 0 and 1 stop at a transfer, with and without a fetch
bubble. Code 2 also allows individual credits. Codes 3 and 4 admit
across transfers, starting each allocation at bank zero or rotating
by sequence number. Crossing 0 stops at the row, 1 allows an ordinary
prefix and 2 allows any ready prefix through the first store. All
schedules stop after a retiring store. Pooling removes fixed bank and
read-port affinity. No schedule establishes a physical frequency.

```sh
c++ -std=c++17 -O3 "$D/floor.cpp" -o "$R/floor"
c++ -std=c++17 -O3 "$D/schedule.cpp" -o "$R/schedule"
"$R/floor" <"$GU/gzu/rtl.raw" | cmp - "$D/floor.csv"
"$R/schedule" "$GU/gzu/rtl.raw" | cmp - "$D/schedule.csv"
"$R/schedule" "$GU/gzu/rtl.raw" gzu > "$R/sensitivity.csv"
"$R/schedule" "$GU/gzu-validation/rtl.raw" gzu-validation > "$R/validation.csv"
tail -n+2 "$R/validation.csv" >> "$R/sensitivity.csv"
cmp "$R/sensitivity.csv" "$D/sensitivity.csv"
```

The [dated open port](https://github.com/OpenXiangShan/nexus-am/tree/1774fda1fb514763df83d3916cf1185225d7b6b1/apps/coremark)
and [binary list](https://github.com/OpenXiangShan/ready-to-run/tree/6b4bcff413dd2f3c091b67f0a81ec15742d765a9)
do not identify the exact build in the 2021 presentation. Compare C
tokens after removing comments and whitespace, without building a
substitute or attributing a performance difference to a specific edit.
