# When can a load use the data port?

The [chapter](../../04_19_4w_lsu.tex) measures three changes on Flow32.
The early access is an optional one-cycle offer to a direct, private RAM,
with the ordinary port taking priority. Only a successful read authorizes
a result, even on a store hit. There is no cache, DMA or concurrent
writer. See the [hardware and test contract](https://github.com/Ypologist/KryptoNyte/tree/adf4ef661ae99e7e51e54883fae516455c56499f/tests/sim/issue_study/lsu).
[KryptoNyte PR 101](https://github.com/Ypologist/KryptoNyte/pull/101) integrated the hardware at
`adf4ef661ae99e7e51e54883fae516455c56499f`. The textbook's pinned Chisel snapshot is unchanged.

## Engineering record

The strings in the first column label measurements. The three generator
arguments are `rapid`, `swift` and `paced`. Always choose the revision too.
The control uses `mulflow`. Local C uses `mul4` with the older row drain.

| Identifiers | KryptoNyte source | What changed |
|---|---|---|
| mulflow | [integrated control](https://github.com/Ypologist/KryptoNyte/tree/2850f2387c207ae0b472536f61483b6eb2c71631) | Eight four-entry rows, registered load write, ordered head port |
| rapid, swift | [2b10965](https://github.com/Ypologist/KryptoNyte/commit/2b10965c0c9ee52cb6e993b5ca0926ab51558bb1) | EX1 address and store count, EX2 private beat, wake and save the value in the completion bank. Swift also checks one older store |
| rapidb, swiftb | [4791195](https://github.com/Ypologist/KryptoNyte/commit/47911954403b01ff5928026d58b04d8923b16129) | Separate returned byte selection and sign extension from the ordered mask and address logic |
| swiftc | 4791195 plus [page-select.patch](page-select.patch) | Compute the adjacent page in parallel with the low displacement sum. Short CoreMark only for performance |
| paced | [e17c9bc](https://github.com/Ypologist/KryptoNyte/commit/e17c9bccf2a5d6cb6eb8436bac2d9006aa88e0d9) | Add rotating admission at issue to page selection. A denied load remains pending |
| pacedb | [5b7bb66](https://github.com/Ypologist/KryptoNyte/commit/5b7bb667efdd60ca31cb92cccc50a01e216db85d) | Compute the grant mask per row, remove the load decision from multiply reservation |
| rapids, swifts, paceds | [396d2de](https://github.com/Ypologist/KryptoNyte/commit/396d2de6901a1947e6669db73e658d3f7cbd7059) | Disable the inherited same-row and held-store bypass for every fallback read. Retain successful private forwarding |
| checks | [f3d8305](https://github.com/Ypologist/KryptoNyte/commit/f3d8305e576a17c8c49fe29de54ac67214d54e1a) | Same RTL, adds the isolated numerical FIR checker and independent signature check |

In `rtl/DeepNyte/rv32i/src/main/scala/scabook/riscv/GenerateDeep.scala`,
`DeepWindow` selects the options. In
`rtl/SpecuNyte/rv32i/src/main/scala/scabook/riscv/RiscvSpeculative.scala`,
follow `storesBefore`, `loadGrant`, `granted`, `ramAddress`, `rapid`,
`entry.resolved`, `terminal`, `request`, `retiringLoads` and `wake`.
The issue slot, physical destination and ROB lifetime stay distinct.
The negative test at [77765fa](https://github.com/Ypologist/KryptoNyte/commit/77765fa2c66e7f3e528e6aa0cda0242ad041cd96)
can be reproduced in that revision with
`(cd rtl/DeepNyte/rv32i && sbt 'testOnly *PacedPrecisionSpec')`.
The stronger test fails on bypassed read permission. Earlier trials are
RAM measurements only. Use the corrected settings for the device contract.

## Validate the tables

From the textbook root on a little-endian host with Python 3.11 or newer,
run the following. Raw firmware and simulator logs stay outside the tree.

```sh
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

* [hardware.csv](hardware.csv) contains six runs on each of 45 images.
  `group0` through `group4` partition all measured clocks. Their weighted
  sum must equal the retirement count. `forwarded` refers only to the
  inherited bypass and must be zero on the corrected settings.
* [times.csv](times.csv) joins each run and two controls by image, whole
  retirement-stream digest and retirement count. [totals.csv](totals.csv)
  sums 22 programs once per optimization level. Each includes the long
  FIR program. The earlier 21-program sum excluded it. The archival DSP
  has no matched source rebuild and enters neither total. An IPC in the
  weighted column divides total instructions by total cycles. The GM
  gives equal weight to the log IPC of each program.
* [fir.csv](fir.csv) checks the entry and return of the isolated filter,
  all 1,024 output stores and the same program-level trace. [short.csv](short.csv)
  is the historical O1 CoreMark program used to screen pipeline cuts.
  [micro.csv](micro.csv) is separate. It records inclusive issue and
  retirement spans plus spacing frequencies as gap x count.
* [observed.csv](observed.csv) records the independent CoreMark100 study.
  `total` is whole-program clocks. `cycles` and `retired` use the timer
  interval. `first` and `last` are inclusive RTL clocks. `begin` and `end`
  are zero-based half-open retirement indices. The six `ram` columns
  cover the **whole** execution, including setup and termination. All
  except `ramCommitted` may count wrong-path work. `access` counts timed
  binding transfers. `memEnd` counts timed groups ending in a load or
  store, whether or not that instruction took the binding port.
  [timer.csv](timer.csv) adds the exact Flow32 rows, labels validation
  separately, and applies the clock for each specific revision.
* [timing.csv](timing.csv) contains mapped cell areas in square micrometres,
  setup periods in ps, endpoint names and digests of the generated RTL
  manifest and mapped netlist. Times use cycles times ps divided by
  1,000,000,000 for ms. `overall` is the slowest measured setup boundary
  with zero I/O delays. The test period is 1,000 ps. Neither boundary
  includes routed interconnect, clock-tree effects or external RAM delay.

## Reproduce the corrected designs

Export `K` for a clean worktree of the merged hardware at
`adf4ef661ae99e7e51e54883fae516455c56499f` (the same source and
tests as f3d8305), `B` for this textbook,
`R` for an empty writable scratch directory, `IMAGES` for the matched
[product archive](https://github.com/Ypologist/KryptoNyte/tree/f3d8305e576a17c8c49fe29de54ac67214d54e1a/tests/sim/issue_study/d7mul)
and `W` for the [official CoreMark work directory](../coremark/README.md).
Use the compiler, libraries, benchmark sources and RISCOF environment
specified in those guides. The public CSV check needs no such archive.
Use a machine with space for the raw traces. The full comparison writes
tens of GB. The three final designs can be checked separately.

```sh
set -eo pipefail
export SIM="$K/tests/sim" CH="$B/Latex/chapter19"
L="$SIM/issue_study/lsu"
M="$CH/products/flow/flow.csv"
mkdir -p "$R/bin" "$R/sealed" "$R/cm"
cd "$K"
for c in mulflow rapid swift paced; do bash tests/sim/check_window.sh "$c"; done
for c in rapid swift paced; do
  d="$R/sealed/${c}s"
  mkdir -p "$d"
  cp "$SIM/build/${c}_sim" "$R/bin/${c}s"
  LSU_OUT="$d/micro" "$L/fixtures.sh" "$c"
  "$R/bin/${c}s" --bin "$IMAGES/o1/coremark/z/code.bin" --tohost 2147745792 \
    --max-cycles 2000000 --log "$d/log-active" > "$d/trace-active"
  cmp "$d/trace-active" "$IMAGES/o1/coremark/z/rtl.raw"
  dir="rtl/DeepNyte/rv32i/generated/$c"
  modules=("$dir"/*.sv)
  test "${#modules[@]}" -eq 6 && test -f "$dir/queues_8x154.sv" || exit 1
  physical_design/asap7/map.sh "${c}s" RiscvSpeculative "$dir"
  physical_design/asap7/sta.sh "$ASAP7_OUT/${c}s"
done
python3 -B "$L/suite.py" "$M" "$IMAGES" "$R/suiteS" "$R/bin/"{paceds,rapids,swifts} -j 3
python3 -B "$L/fir.py" "$M" "$IMAGES" "$R/firS" "$R/bin/"{rapids,swifts,paceds}
```

Prepare the ASAP7 environment first as described in the
[flow guide](https://github.com/Ypologist/KryptoNyte/tree/f3d8305e576a17c8c49fe29de54ac67214d54e1a/physical_design/asap7).
Use the same RVT TT Liberty, 0.70 V, 25 degrees C, 2 fF and 50 ps input
transition throughout. Leave the memory and I/O boundary unchanged.

Use a fresh generated directory for each revision. The mapper reads every
`.sv` file there. Our first comparison found an obsolete
`queues_8x159.sv` beside the six current files. Yosys removed the unused
module. All six live inputs had identical hashes on the clean run.
Rapid and Swift reproduced their original netlists. Paced went from
264,023 cells and 25,563.17232 µm² to 264,024 and 25,563.12858 µm²
with identical reported periods and logical endpoints. The CSV records
the clean run. A separate repeat using Yosys 0.52 (`fee39a3`) and
OpenSTA 3.1.0 reproduced the clean Paced netlist and all eleven path
reports byte for byte.

For GU and validation use the original `gzu` and `gzu-validation` builds
from the [CoreMark guide](../coremark/README.md). Reproduce the native
CRCs and run its `reference.py` first. Only these two keys are needed.
The observer samples the same instructions with an additional compile
flag selecting the private RAM adapter. Omit `--sim` to check existing
raw files. The comparator checks every record, including code outside
the timer. No submitted score or minimum-duration claim is implied.

```sh
cd "$CH"
bash coremark/observer.sh rapid swift paced
for c in rapid swift paced; do
  for k in gzu gzu-validation; do
    python3 -B lsu/coremark.py "$W" "$R/cm" "${c}s" "$k" --sim "$W/bin/$c"
  done
done
c++ -O3 -std=c++17 -Wall -Wextra -Werror lsu/bounds.cpp -o "$R/bounds"
"$R/bounds" "$W/gzu/spike.raw" 11291 27864629 > "$R/bound.csv"
python3 -B lsu/scan.py "$R/bounds" "$IMAGES" "$R/relax.csv"
cmp "$R/bound.csv" lsu/bound.csv
cmp "$R/relax.csv" lsu/relax.csv
```

[bound.csv](bound.csv) and [relax.csv](relax.csv) are optimistic clock
floors. The schedule drops the initial 32 instructions and their result
dependencies. Grant time is at least the maximum of both input ready
times and retirement of the instruction 32 places earlier. Retirement
cannot precede the previous retirement, the fourth predecessor plus
one, or grant plus six clocks (eight for a product). There is unlimited
issue, known control flow, no memory-alias edges and no port or bank
limits. Dropping those constraints gives away work. Such a schedule is
unsafe to execute. Only the 4/5/5 column uses the actual minimum
ordinary, load and product grant intervals. The remaining columns
ask what would happen to that floor under different wakeup assumptions.

## Replaying the historical controls

Use isolated directories for each revision in the table. Generate from
`rtl/DeepNyte/rv32i` via `sbt "runMain scabook.riscv.GenerateDeep $c"`,
then run `ISSUE_WIDTH=$c bash tests/sim/build_issue_sim.sh` from its
root. Use the observer in this textbook against that checkout's
`SIM`, and the suite, FIR and fixture runners at f3d8305. Map each
generated directory using its data identifier. For Page apply the
patch to a clean 4791195 checkout with `git apply`. The resulting
RiscvSpeculative.scala Git blob is `0b86031783f5e770fb83c1867c2f0f97f080a26f`.
The first screening used immediate RAM responses. The e17c9bc
adapter drives readiness even when a speculative request first appears.
For the variable-wait B fixtures use the later adapter at 9d53031 with the same generated Rapid B,
Swift B and Paced B RTL. Run all four cores together with
`LSU_OUT="$R/final-micro" "$L/fixtures.sh" mulflow rapid swift paced`.

Use the IDs as simulator filenames and output directories for the two
B suites and for the B FIR captures. Save the short trace and log
as `trace` and `log` under `first/quick/{rapid,swift}` for A and
`quick/{rapid,swift}` for B. Other short controls go in
`quick/{mulflow,swiftc,paced,pacedb}`. Run GU performance once for
each A and both keys on B. Preserve the full directory of each
observer in `$R/cm/<id>/<key>`. For the complete archive, collect with

```sh
python3 -B "$CH/lsu/collect.py" "$R" "$IMAGES" "$R" \
  "$R/suite/suite.csv" "$R/suiteP/suite.csv" "$R/suiteS/suite.csv"
python3 -B "$CH/lsu/timing.py" "$K" "$ASAP7_LIB" "$ASAP7_OUT" "$R/timing.csv"
for f in observed hardware micro short timing fir; do cmp "$R/$f.csv" "$CH/lsu/$f.csv"; done
```

The checked data and [table generator](../lsu_tables.py) preserve
unsuccessful timing trials and keep the binary-only DSP out of the
source cohorts. Only the corrected designs appear alongside the
originals in the new cumulative table.
