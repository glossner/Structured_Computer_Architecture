# Combining the DeepNyte controls

[Chapter 19](../../04_19_4x_ports.tex) starts from the **corrected**
Paced and measures each addition. See the [hardware and bus contract](https://github.com/Ypologist/KryptoNyte/blob/5d393ce9744057198fe995d49ab410fd67da164b/tests/sim/issue_study/lsu/CUMULATIVE.md).
[KryptoNyte PR 102](https://github.com/Ypologist/KryptoNyte/pull/102)
integrated the tested content at
[13e0c99](https://github.com/Ypologist/KryptoNyte/commit/13e0c991d6ea807145d9cf48bda5e09c4a606e56).
Its tree is identical to the reviewed head. Keep the textbook
release pin for the original teaching snapshot.

## Source ledger

All new settings keep four issue banks, 32 ROB entries, 80 physical
registers, four pipelined four-stage product lanes, ten stages through
completion and separate ordered retirement. All keep the 64-counter
direction predictor. Use these exact revisions to reconstruct the
step-specific RTL manifests in [timing.csv](timing.csv).

| Setting | Parent | KryptoNyte step | Changed signal or boundary |
|---|---|---|---|
| paceds | pacedb | [396d2de](https://github.com/Ypologist/KryptoNyte/commit/396d2de6901a1947e6669db73e658d3f7cbd7059) | Corrected ordered fallback, argument `paced`. See the [earlier controls](../lsu/README.md) |
| pstack | paceds | [d79f3da](https://github.com/Ypologist/KryptoNyte/commit/d79f3daced5061b3438072758c15c1594d5dd4d6) | `returnDepth = 8`, speculative and committed copies |
| pahead | pstack | d79f3da | `steer`, parked WB fetch correction confirmed at commit |
| ptag | pahead | d79f3da | `relay` and `tagMatch`, parallel operand matching and forwarding |
| plink | ptag | [8a94451](https://github.com/Ypologist/KryptoNyte/commit/8a94451de4822ca4d3d1ca6d3813cec836083d0b) | `fastInteger`, allow RR producer to qualify the next grant and save short EX1 data |
| pqueue | ptag | [acecb6d](https://github.com/Ypologist/KryptoNyte/commit/acecb6dc87e0af3fc2ec0d24c5cd1e1f6499f314) | `storeDepth = 8`, independent address/data collection and youngest overlap |
| ptwin | pqueue | [bdc88ae](https://github.com/Ypologist/KryptoNyte/commit/bdc88aefca022d9d55214a1e4e7cc0e288c051af) | `loadPorts = 2`, RR selection, EX2 response and another PRF write |
| pslice | ptwin | [1ed51dc](https://github.com/Ypologist/KryptoNyte/commit/1ed51dc3e6c7f7f6ba65e4501bc4d1adcb49d47b) | `balanceStores`, EX1 age interval and parallel EX2 formatting |
| pburst | pslice | [6515245](https://github.com/Ypologist/KryptoNyte/commit/6515245aad747f0d80bdbf2655e3ae8a24b1552e) | Add `fastInteger` to the two-port path |
| pfinish | pburst | [b748b89](https://github.com/Ypologist/KryptoNyte/commit/b748b8942f50611bfb36f4f1a03e37d128d1feeb) | `finishStores`, port mask at EX1, saved one-hot winner and data selected in WB |

Follow `DeepWindow` in `rtl/DeepNyte/rv32i/src/main/scala/scabook/riscv/GenerateDeep.scala`.
In `rtl/SpecuNyte/rv32i/src/main/scala/scabook/riscv/RiscvSpeculative.scala`
follow `PendingStores`, `storeHold`, `storesBefore`, `sourceMask`,
`fragment`, `loadGrant`, `operand`, `shortData`, `privateBeat` and `wake`.
The old settings remain available. Tag with `zmmul` uses its two-stage
execute path and ordinary head loads. Flow32 has four-stage products
and the older head loads. Their timer and clock records are imported
from [scalar_zmmul](../scalar_zmmul/) and the [product study](../products/flow/).

The first Pslice edits [42f12cf](https://github.com/Ypologist/KryptoNyte/commit/42f12cfdfdc2a4b1dbc1f2de48887178384548b9)
and [e0a98e6](https://github.com/Ypologist/KryptoNyte/commit/e0a98e62bebf448b023a3ee5dc0fb4b71913dade)
failed elaboration or compilation. The measured revision uses explicitly
sized registers. Use the final driver when replaying the earlier hardware.
In particular the initial Pqueue driver omitted the Ahead observation
flag. The measurement uses the corrected adapter from bdc88ae. The
response and fragment probes are in [28305a0](https://github.com/Ypologist/KryptoNyte/commit/28305a0555e115f24670e5fe3000536638ae2177)
and [fae27c4](https://github.com/Ypologist/KryptoNyte/commit/fae27c4df8fd0015e45b9427577aef0e82c25932).
The final directed release check is in [91bb79f](https://github.com/Ypologist/KryptoNyte/commit/91bb79faa8c5e152a8a0df0b7e8ced43af15d3d8).

## Check the archive without firmware

```sh
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

* [hardware.csv](hardware.csv) records 405 new whole-program RTL runs.
  [times.csv](times.csv) joins the 45 corrected control runs by exact
  image digest, whole retirement-stream digest, output and instruction
  count. Five retirement buckets reconstruct every clock and instruction.
  [totals.csv](totals.csv) includes 22 programs per setting and build.
  The archival DSP stays separate. IPC divides sums. GM weights each
  program equally in log space. Each relative time uses the same-build
  corrected Paced. [filter.csv](filter.csv) separates kernel and complete
  FIR program times. [fir.csv](fir.csv) preserves the call boundaries.
* [observed.csv](observed.csv) contains both GCC 100-iteration images.
  [timer.csv](timer.csv) compares measurements including Flow32 and
  Tag+Z. The images and reference CRCs are in [the original manifest](../coremark/references.csv).
  `begin` and `end` are half-open instruction indices. Timer clocks run
  from `first` through `last` inclusive. `total` includes setup and
  termination. All `whole_` fields come from the **whole-image** log.
  Whole private hits count successful speculation. Kept loads exclude
  squashed work. Timer `access` counts binding transfers, including
  stores. Only the six `idle` counters partition zero-retirement clocks.
  Issue includes fragments and wrong-path work. Occupancy, blocked ROB,
  no grants and no retirements can overlap.
* [occupancy.csv](occupancy.csv) recovers the original Paced sum of
  occupied rows and pending slots from the same checked recordings.
  Reproduce it with `python3 -B ports/occupancy.py "$PACED/suiteS/paceds" ports/occupancy.csv`
  from this chapter's data directory. The remaining inputs already have
  both counters. The per-program and aggregate CSVs divide sums by
  clocks. Issue usage divides all grants by four times clocks. Bank
  contention, dispatch pressure and retirement percentages count
  overlapping events. Legacy `fetch` and `fwords` count potential
  service after visible ROB, PRF and redirect blocks. An independent
  store-slot hold can suppress dispatch, so those fields cannot
  measure actual new fetches on the queue variants.
* [micro.csv](micro.csv) covers independent, dependent and load-use
  streams. [probes.csv](probes.csv) checks grant spacing and issue-bank
  conflicts. [responses.csv](responses.csv) counts physical successes
  and separate store operands at RR. The zero-wait test pairs EX2
  acceptance with each measured grant three clocks earlier.
  [trace.csv](trace.csv) follows the first eight zero-wait Pfinish
  loads at `striped_begin` in `cumulative.S`. Status 17 means eligible
  and successful. The PCs come from the linked test image.
  [kernel.csv](kernel.csv) partitions eligible attempts within the FIR
  retirement-clock interval. The kernel run has no injected delays.
  `unproven` includes ambiguous or departing older stores. A successful
  forwarding decision still needs permission and a successful response.
* [bound.csv](bound.csv) and [relax.csv](relax.csv) use the same
  [recurrence](../lsu/bounds.cpp) for the GU timer and each complete
  program, respectively. Each grants perfect fetch, unlimited issue,
  no alias edges and the first 32 results for free. The grant gaps are
  one for ordinary producers, five for products and one to five for
  loads. Four-wide in-order retirement, a 32-entry window and the
  minimum completion delays remain. The relaxation is unsafe as an
  execution policy. These are lower bounds on clocks under the stated
  model, never measured IPC.
* Cell areas are in square micrometres. Times use unrounded
  `cycles * period_ps / 1e9` in ms and divide by 1e6 for microseconds.
  `r2r` is mapped register-to-register setup. `overall` takes the maximum
  over the four setup boundaries including interfaces. See the named
  endpoints, clock-to-Q, cell delay, setup and maximum path fanout.
  The test clock is 1,000 ps, with 50 ps input transition, zero I/O
  delay, 2 fF loads and ASAP7 RVT TT 0.70 V at 25 C. The mapped
  core includes the queue, PRF and selection logic. The scratchpad,
  wire and clock-tree delays are excluded. A second actual read path
  is required even though the external storage contributes no area
  or delay here.

## Reproduce with the original inputs

Use a clean hardware checkout `K` at
`5d393ce9744057198fe995d49ab410fd67da164b`, this book checkout `B`,
an empty scratch directory `R` and the environment from the
[previous memory study](../lsu/README.md). Set `IMAGES` to the matched
[product inputs](https://github.com/Ypologist/KryptoNyte/tree/5d393ce9744057198fe995d49ab410fd67da164b/tests/sim/issue_study/d7mul)
and `GU` to the [100-iteration work directory](../coremark/README.md)
containing `reference`, `gzu` and `gzu-validation` with native and Spike
records. The benchmarks are external inputs. Each `code.bin`, including
the separate binary-only DSP, must match [flow.csv](../products/flow/flow.csv).
The scripts reject a different build.

```sh
set -eo pipefail
export CH="$B/Latex/chapter19" SIM="$K/tests/sim" W="$R/observer"
export L="$SIM/issue_study/lsu" M="$CH/products/flow/flow.csv"
CPUS=(pstack pahead ptag plink pqueue ptwin pslice pburst pfinish)
mkdir -p "$R/bin" "$R/cm" "$R/monitor" "$R/archive"
cd "$K"
for c in paced mulflow tag "${CPUS[@]}"; do
  bash tests/sim/check_window.sh "$c"
done
for c in "${CPUS[@]}"; do
  cp "$SIM/build/${c}_sim" "$R/bin/$c"
  LSU_OUT="$R/micro/$c" bash "$L/fixtures.sh" "$c"
  LSU_OUT="$R/probes/$c" bash "$L/cumulative.sh" "$c"
  python3 -B "$L/fir.py" "$M" "$IMAGES" "$R/fir/$c" "$R/bin/$c"
done
python3 -B "$L/fir.py" --observe "$M" "$IMAGES" "$R/monitor" \
  "$R/bin/"{pburst,plink,pqueue,pslice,ptag,ptwin,pfinish}
bash "$CH/coremark/observer.sh" "${CPUS[@]}"
for c in "${CPUS[@]}"; do
  for k in gzu gzu-validation; do
    python3 -B "$CH/lsu/coremark.py" "$GU" "$R/cm" "$c" "$k" --sim "$W/bin/$c"
  done
done
```

For the full batch, stream each trace against the validated archive.
The regular driver can instead retain the traces if space permits.
The streaming path checks all 28 bytes per record, length, count, hash,
result and retirement histogram. It avoids a fresh raw copy per design.

```sh
for raw in "$IMAGES"/*/*/z/rtl.raw; do
  program=$(basename "$(dirname "$(dirname "$raw")")")
  build=$(basename "$(dirname "$(dirname "$(dirname "$raw")")")")
  mkdir -p "$R/archive/$build/$program"
  ln -s "$raw" "$R/archive/$build/$program/rtl.raw"
done
python3 -B "$L/suite.py" "$M" "$IMAGES" "$R/suite" "$R/bin/"* \
  --compare "$R/archive" -j 2
python3 -B "$CH/ports/collect.py" "$R" "$R/collected"
cd "$CH"
c++ -O3 -std=c++17 -Wall -Wextra -Werror lsu/bounds.cpp -o "$R/bounds"
"$R/bounds" "$GU/gzu/spike.raw" 11291 27864629 --bypass > "$R/bound.csv"
python3 -B lsu/scan.py "$R/bounds" "$IMAGES" "$R/relax.csv" --bypass
cmp "$R/bound.csv" ports/bound.csv
cmp "$R/relax.csv" ports/relax.csv
```

Compare CSVs by their keys because the order of independent jobs
can differ. Keep the final observer and counters even for an earlier
hardware step. All settings use `GenerateDeep` and the normal sbt,
Verilator and RISCOF entry points. The two store releases in
`PfinishReleaseSpec` are selected by `check_window.sh pfinish`.

## Repeat the timing boundary

Use [the KryptoNyte flow](https://github.com/Ypologist/KryptoNyte/tree/5d393ce9744057198fe995d49ab410fd67da164b/physical_design/asap7)
with Yosys 0.52 `fee39a3` and OpenSTA 3.1.0
`76c4d6df3537ccce331b5caa812196c3330ba7c4`. The prepared RVT TT Liberty
SHA-256 is `86f53ce9a8ab73857f4020a5db7dd82694bef2162572c432ecda7c27e22ad0fa`.
Set `ASAP7_LIB` to its absolute path and put the selected `sta` on PATH.
Use a new generated directory per revision. The driver reads every
SystemVerilog source there. The following commands measure the common
integration tree after the gates above.

```sh
export ASAP7_OUT="$R/repeat"
cd "$K"
for c in paced "${CPUS[@]}"; do
  dir="rtl/DeepNyte/rv32i/generated/$c"
  physical_design/asap7/map.sh "$c" RiscvSpeculative "$dir"
  physical_design/asap7/sta.sh "$ASAP7_OUT/$c"
done
python3 -B "$CH/lsu/timing.py" "$K" "$ASAP7_LIB" "$ASAP7_OUT" "$R/repeat.csv" \
  --cores paced "${CPUS[@]}"
```

For step-specific timing, elaborate each setting at its ledger commit
in its own clean worktree with
`(cd rtl/DeepNyte/rv32i && sbt "runMain scabook.riscv.GenerateDeep $c")`.
Use the same mapping script, top module and STA script on each resulting
directory. [timing.csv](timing.csv) records the nine new steps.
[repeat.csv](repeat.csv) records the clean integration check, including
`paced`. Reuse a previous map only if all generated input hashes match.
Expect differences in generated internal names and ordering. Identical
periods alone cannot establish functional equivalence.

On the integrated source the internal and overall periods, limiting
registers and path budgets agreed at the reported precision for all
ten settings. Pburst moved from 303,231 to 303,236 cells and from
29,028.85290 to 29,028.86748 square micrometres. The other areas and
counts agreed. The Pfinish elaboration had identical generated input
hashes so it shares its original map. The earlier settings were
remapped separately. The script checks these differences explicitly.
