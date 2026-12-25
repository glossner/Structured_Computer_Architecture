# What did the 64-entry window buy?

[Chapter 19](../../04_19_4y_carry.tex) selects **Pulse64** using the
original FIR schedules and compiled calls. CoreMark is a subsequent
measurement with this setting fixed. The [cumulative table](../../04_19_5_cumulative.tex)
keeps these runs separate from the earlier 22-image batches. The
experiment uses the public KryptoNyte tree independently of the
textbook's pinned release.

## Engineering record

[KryptoNyte PR 103](https://github.com/Ypologist/KryptoNyte/pull/103)
merged as [340345f](https://github.com/Ypologist/KryptoNyte/commit/340345f4a822b4538c67fc5bfb40032661816579).
Its tree matches [7d98d16](https://github.com/Ypologist/KryptoNyte/tree/7d98d167e15ec0631643a1b5e712571fbe046491).
Read the [configuration matrix](https://github.com/Ypologist/KryptoNyte/blob/340345f4a822b4538c67fc5bfb40032661816579/tests/sim/issue_study/lsu/CARRY64.md),
the [Flow64 and Pair64 ledger](../products/window/README.md),
[free names](../names/README.md), [Tag](../throughput/README.md),
[block trials](../blocks/README.md) and [Paced through Pfinish](../ports/README.md).

In `rtl/DeepNyte/rv32i/src/main/scala/scabook/riscv/GenerateDeep.scala`,
`DeepWindow` starts this comparison at Pfinish. Follow `Window`,
`PendingStores` and `RiscvSpeculative` in
`rtl/SpecuNyte/rv32i/src/main/scala/scabook/riscv/RiscvSpeculative.scala`.
The four optional variants leave all earlier presets intact.

| Control | Change | Evidence |
|---|---|---|
| [Carry64](https://github.com/Ypologist/KryptoNyte/commit/d305ac3f0fa397750cb62c617de9a090015037b6) | `pfinish.copy(entries = flow64.entries)` resizes the ROB, pending and completion rows and the PRF | The [capacity and ticket tests](https://github.com/Ypologist/KryptoNyte/commit/062ee49c391cce1bd33e4823d62654b97f8fb519) cover 63 dependent writers, modulo-128 store age and precise recovery |
| [Launch64](https://github.com/Ypologist/KryptoNyte/commit/602ca543e6ab7eaece1b6c59ef3f61abe9f93a9d) | Sample `available(incoming)` at issue-row insertion | Removes one lost grant on the MUL stream. The two C calls regress to 12,636 and 11,101 clocks |
| [Pulse64](https://github.com/Ypologist/KryptoNyte/commit/3bdd9111de0a0f8b2a9fb452d548501b386dd43a) | Record qualified `pulseName` at insertion, select `pulse` on grant and retain a match on a simultaneous insertion | Fixed result classification leaves the RR selection path. One independent bubble moves from clock 8 to 9. C calls take 6,387 and 6,188 clocks |
| [Surge64](https://github.com/Ypologist/KryptoNyte/commit/d47290da0226aa756219606565a3fcbbee292321) | Also sample incoming scoreboard readiness for products | All 4,096 independent multiplies fit in 1,024 clocks. Interleaving takes 78 more clocks than Pulse64 |

The original Launch64 parent declaration in 40facfb failed initialization
and the Pulse64 name in 7bf7cbf collided with another Scala value.
Use the corrected revisions. The initial two-read checker assumed that
an older signature store would already have retired. The wider window
violates that premise. [8a94806](https://github.com/Ypologist/KryptoNyte/commit/8a948061466302faff5465f9037d8e75c0d29003)
keeps the original mixed test and checks a second isolated program.
In the original Pulse64 zero-wait trace inspect clocks 139, 142, 158
and 160. A refusal must be explained and followed by a binding read.
The isolated zero-wait checker matches each load to its own response
port three clocks later. With 6 and 19 waits it checks architectural
results and progress of the second port during a wait.

## What the files count

* [products.csv](products.csv) has six Spike-checked straight-line
  cases on 17 configurations. The 7,168 FIR instructions begin at
  0x80000040. The 4,096 arithmetic instructions begin at 0x80000010.
  `issueN` counts all kernel grants and `retireN` the retirement widths,
  each over its own inclusive first-to-last interval. `grantN` covers
  **products alone** between the first and last product grants.
  `rob_block` counts allocation stalls during the retirement interval
  where instrumented. A blank means unavailable. `whole_prf` counts
  the complete program. Each trace hash covers setup through exit.
  Every interleaved case retires 1,792 groups of four. `linked` counts
  actual paired retirements, including the separate Pair64 control.
* [integer.csv](integer.csv) replays the original 4,096 and 32,768
  independent ADDIs and 64 dependent ADDIs. Verify both the program
  and stream hashes against the [retirement control](../retirement/controls.csv).
  [memory.csv](memory.csv), [probes.csv](probes.csv) and
  [responses.csv](responses.csv) keep memory waits, conflicts and SQ
  fragment observations separate. The isolated program retires 1,090
  instructions, the mixed one 962. A single read can occupy a whole
  issue bank even if the other physical port is idle.
* [fir.csv](fir.csv) keeps the original program counters and call-clock
  convention `(kernel_start_exclusive, kernel_end]`. [ports.csv](ports.csv)
  partitions early attempts. They include speculative work.
  [times.csv](times.csv) covers both intervals on each of 136 runs.
  Times in microseconds are measured clocks times mapped ps divided
  by one million. The `interface` columns substitute the all-path period.
  Relative time divides each internal estimate by Pfinish on the same
  image and interval. Speedup is the reciprocal. This also applies to
  the separate CoreMark timer file.
* [timing.csv](timing.csv) uses the generated files from the integrated
  KryptoNyte code. Check each RTL manifest against the clean simulation
  input before associating its period with a run. During development
  two top-file digests changed. Remapping the tested Carry64 and
  Launch64 files confirmed the same periods and areas. The prior
  [flow](../products/flow/timing.csv) and [P series](../ports/repeat.csv)
  rows supply the control timing. A fresh Flow64 map repeated
  760.3494 ps internally and 858.1743 ps overall. Use the same Yosys
  0.52 and OpenSTA 3.1.0 flow, ASAP7 RVT TT 0.70 V, 25 C, 2 fF,
  50 ps transition, zero I/O delay, 1,000 ps test point. Cell areas
  are in square micrometres. Neither the external two-read memory nor
  routed wiring and clock distribution is included.
* [observed.csv](observed.csv) has the two full 100-iteration GU
  inputs. [timer.csv](timer.csv) compares them with the earlier
  [same-image controls](../ports/observed.csv) in milliseconds.
  `whole_` separates complete runs from timer counters.
  `coremark/meter.hpp` uses 16 occupied rows for the new presets
  instead of eight. The observer counts both boundary clocks and
  only the timed instructions. The two images retain [their original
  GCC 14.2 flags, stream boundaries and CRCs](../coremark/references.csv).
  The full RTL streams match Spike and the recorded SHA-256 values.
  Native GCC 15.2 validation with the same seeds gives all five matching
  CRCs. Both short native runs report the expected minimum-duration
  error. These are functional references and RTL timings. No official
  CoreMark score is claimed.

## Reproduce

Check the archive without benchmark sources from the textbook root.

```sh
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

For hardware replay use Bash, a clean `K` at the merge above, this
book checkout `B`, and a new scratch directory `R`, all absolute.
Follow the [previous environment instructions](../ports/README.md)
for Spike, Verilator, the cross toolchain, sbt and the prepared
`ASAP7_LIB`. Set `IMAGES` to the original Clang 21.1.8
[product inputs](../products/flow/flow.csv) and `GU` to the work
directory from the [CoreMark guide](../coremark/README.md) containing
`reference`, `gzu` and `gzu-validation`. Only two C FIR images are
needed here. Benchmark sources, binaries and full traces stay outside
the book. Failure to match an image or stream invalidates its comparison.

```sh
set -eo pipefail
cd "$K"
export SIM="$K/tests/sim" CH="$B/Latex/chapter19" W="$R/cm"
export ASAP7_OUT="$R/mapped"
L="$SIM/issue_study/lsu"
Z="$SIM/issue_study/d7mul"
mkdir -p "$R"/{bin,checks}
c++ -std=c++17 -O3 -Wall -Wextra "$Z/check.cpp" -o "$R/check"
old=(mulflow flow64 pair64 paced pstack pahead ptag plink pqueue ptwin pslice pburst pfinish)
new=(carry64 launch64 pulse64 surge64)
for c in "${old[@]}" "${new[@]}"; do
  bash tests/sim/check_window.sh "$c"
  ln -s "$SIM/build/${c}_sim" "$R/bin/$c"
  d="$R/run/$c"
  python3 -B "$Z/products.py" "$R/bin/$c" "$R/check" "$d/products" --units 4
  flag=()
  case "$c" in mulflow|flow64|pair64) ;; *) flag=(--observe);; esac
  python3 -B "$L/fir.py" "${flag[@]}" "$CH/products/flow/flow.csv" "$IMAGES" "$d/fir" "$R/bin/$c"
done
python3 -B "$CH/carry64/verify_fir.py" "$SIM" "$IMAGES" "$R"
python3 -B "$CH/carry64/integer.py" "$SIM" "$R/addi" "${old[@]/#/$R/bin/}" "${new[@]/#/$R/bin/}"
for c in "${new[@]}"; do
  python3 -B "$Z/check_carry.py" "$R/run/flow64/products/products.csv" "$R/run/$c/products/products.csv"
  LSU_OUT="$R/micro/$c" bash "$L/fixtures.sh" "$c"
  LSU_OUT="$R/probes/$c" bash "$L/cumulative.sh" "$c"
  rtl="$K/rtl/DeepNyte/rv32i/generated/$c"
  (cd "$rtl" && sha256sum *.sv >"$R/checks/$c.rtl")
  bash physical_design/asap7/map.sh "$c" RiscvSpeculative "$rtl"
  bash physical_design/asap7/sta.sh "$ASAP7_OUT/$c"
  python3 -B "$CH/lsu/timing.py" "$K" "$ASAP7_LIB" "$ASAP7_OUT" "$R/$c-clock.csv" --cores "$c"
done
bash "$CH/coremark/observer.sh" pulse64
for k in gzu gzu-validation; do
  python3 -B "$CH/lsu/coremark.py" "$GU" "$R/cm" pulse64 "$k" --sim "$W/bin/pulse64" --stream
done
python3 -B "$CH/carry64/collect.py" "$R" "$R/checked"
for file in "$R/checked/"*.csv; do cmp "$file" "$CH/carry64/$(basename "$file")"; done
```

Pass the binaries to `integer.py` in the same order as `old` and
`new` for a byte-exact CSV comparison. The stream option uses
`/dev/stdin` on Linux and checks each record with the original C++
comparator while hashing every byte. It saves no duplicate raw GU file.
