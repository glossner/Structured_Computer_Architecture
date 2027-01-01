# Measuring the same processors with a second toolchain

The original [design and image records](../records.json) stay fixed.
Use the processor key to join a configuration to its [lineage and
controls](../processors.csv). Each row in [paired.csv](paired.csv)
compares a completed ISA and input cohort against itself. For RV32I,
use the 22 individual programs. The introductory Zmmul comparison
uses just the DSP image. Never add the two cohorts.

## Repeat the checks

From `Latex/chapter19`, with Python 3.12 or later, run

~~~sh
python3 -B replay_tables.py --check
python3 -B -m unittest test_replay_multiply test_replay_tables
~~~

Omit `--check` to regenerate `paired.csv`, `times.csv` and
`width_rows.tex`. The chapter reads the generated rows. The tests
also change individual inputs to check that the validator rejects a
mixed comparison. No hardware tools are needed for this table check.

For hardware generation use the [pinned KryptoNyte replay
procedure](https://github.com/Ypologist/KryptoNyte/blob/ab2616ddac0c43d09dc37c78735ab0850028b095/tests/sim/REPLAY.md)
and [tool lock](https://github.com/Ypologist/KryptoNyte/blob/ab2616ddac0c43d09dc37c78735ab0850028b095/tests/sim/replay_lock.json).
Export the design at the revision in `mapping.csv`. The introductory
scalar sources come from the accompanying textbook at their recorded
revision. Use their [scalar replay](../replay_scalars.py) and the
separately identified Zmmul correction. Run the matching conformance
and workload entry points before mapping the generated RTL. Preserve
both the raw manifest and the comparison against the original RTL.
A compiler banner changes the raw hash. Any other change requires a
separate check of the logic.

## Read the receipts

* [inputs.json](inputs.json) identifies the tool lock, original record,
  S3 suite digests and mapping inputs. The final stack uses Temurin
  25.0.5.1+2, sbt 2.1.4, Scala 2.13.18, Chisel and plugin 7.17.0,
  firtool 1.162.0, Verilator 5.032, Yosys 0.72 with its ABC, and
  OpenSTA 3.1.0 from the 26Q4 OpenROAD source lock.
* [mapping.csv](mapping.csv) gives the source revision, top, generated
  RTL, simulator result and netlist digests, mapped cell area, path
  groups and timing checks. Use the common 126-cell ASAP7 RVT typical
  library at 0.70 V and 25 °C. The clock constraint is 1,000 ps with
  ideal clock distribution, 50 ps input transition, zero external
  delays and 2 fF output loads. A period above 1,000 ps misses that
  constraint. These are mapped estimates before placement.
* [runs.csv](runs.csv) gives the workload hash, result, retired
  instructions and cycles. Where the original harness emits a retirement
  stream we also compare its digest. An empty scalar trace field means
  that harness supplies signature and count checks. The original
  nonpipelined multiply configuration still times out. It has no estimate
  of time to completion.
* [times.csv](times.csv) uses cycles times period in picoseconds divided
  by a million for microseconds per image. The internal period includes
  register launch and setup. The unrestricted period includes interface
  paths too. Aggregate times in milliseconds divide the corresponding
  products by a billion. Aggregate IPC divides total instructions by
  total cycles. The geometric mean instead weights each program equally.
  Relative time and speedup use `issue1` or `zfe` within the replay.
* [factors.csv](factors.csv) varies one input per link in the S3 study.
  Its equivalence checks compare outputs and next-state functions at
  corresponding register boundaries. [widths.csv](widths.csv) instead
  holds each original width's RTL fixed and crosses two Yosys versions
  with two ABC versions. The first letter selects Yosys and the second
  ABC. Here `p` denotes 0.52 and `m` denotes 0.72.

A mapping alone does not qualify a design for the paired timing table.
Adding a row requires the complete workload set for its cohort, successful
hardware checks, the matched timing receipt and the original observation
for every compared field.

## Earlier simulation ports

The [small-core lab](legacy/README.md) separates the original and
regenerated inputs for ZeroNyte, cached ZeroNyte, TetraNyte and
OctoNyte. It includes the comparison at the mapped logic boundary.
These adapters expose clock and signature checks. Their Spike counts
are reference observations. They do not enter the retirement suites.

## Recheck the floating-point machine

[fp.json](fp.json) links the simulator, execution records and mapped
circuit at [2850f23](https://github.com/Ypologist/KryptoNyte/tree/2850f2387c207ae0b472536f61483b6eb2c71631)
to [the original results](../deepfp/README.md). Use the later
[exporter](https://github.com/Ypologist/KryptoNyte/blob/ea1e7d13c75ae8ad53a772d4e12bcd21f79cd2b1/tests/sim/replay_build.py)
for this revision so the source filters and HardFloat selection apply
to the entire design. Start at the exported CPU root, set `HARD_FLOAT`
to the pinned dependency and run
`bash tests/sim/deepfp/check.sh "$OUT/gate"` in a fresh scratch area.
Keep `tests/sim/build/deepfp_sim` as `SIM`. Map the `DeepNyteFp` top from
`rtl/DeepNyte/rv32i/generated/fp` with the common core flow.

For each of the twelve original H runs, place `code.bin` and `code.elf`
in a fresh working directory. Set `CHECK` to the absolute path of
`tests/sim/deepfp/check_trace.py`. Set `PROGRAM` to the workload name.

~~~bash
set -eo pipefail
options=()
if [[ "$PROGRAM" == sor ]]; then options+=(--trace roi.trace); fi
"$SIM" --bin code.bin --tohost 0x80040000 --log rtl.log \
    --max-cycles 160000000 "${options[@]}" > rtl.raw
python3 -B "$CHECK" "$PWD"
sha256sum code.bin code.elf verified.json rtl.raw
~~~

Each run reproduced its archived `hardware.csv` full trace and its
Spike-checked summary. The two SOR records also reproduce the interval
between the two markers, inclusive. [fp_times.csv](fp_times.csv)
uses this interval only for SOR. The five-program totals exclude it.
The rerun measures DeepNyteFp against itself. The paired software
comparison in `deepfp/times.csv` retains its original periods.

## Repeat the 29 short multiply comparisons

Use the [reviewed source](https://github.com/Ypologist/KryptoNyte/tree/0023171fbbd33b09d96406afdda796a14cf42303)
with the `current` build export and the [product inputs](../scalar_zmmul/README.md).
Set `K` to that export, `RUN` to a new results directory and `IMAGES`
to the original image directory. In `Latex/chapter19` run

~~~sh
export K RUN IMAGES
for key in issue1 issuestaged issuecycle issue2 issue3 issue4 reorder \
           specu unified early combined balanced pair32 quad32 quad64 \
           deep retimed tag scout simul1 simul2 simul4 solo1 solo2 solo4
do
    for step in control product o1
    do
        bash scalar_zmmul/replay.sh "$step" "$key" || exit 1
    done
    case "$key" in
        issue1|issuecycle|issue4|tag) bash scalar_zmmul/replay.sh o3 "$key" || exit 1 ;;
    esac
done
python3 -B recheck_short.py "$K" "$RUN"
~~~

[The checker](../recheck_short.py) opens both control and extended
runs, hashes single-hart retirement records and checks the simultaneous
runs' per-hart statistics and digests. It uses the original collector's
field order. The second 87-row capture reproduces
[short.csv](../scalar_zmmul/short.csv) exactly, including the identity
of the last finisher. These observations cover setup and exit. Keep
the 100-iteration timing intervals and each design's STA separate.

The [paired maps](multipliers.json) give the original and extended
cores separate timing reports. For each key, the `control` design
runs the software image. The `product` design runs that same image
and the product image. All three estimates appear in
[multiplier_times.csv](multiplier_times.csv), once at the limiting
register path and once at the unrestricted limit. Divide clocks
times picoseconds by a million for microseconds. Use the slowest
finishing hart when several share the core.

For a fresh map, use the [ASAP7 scripts](https://github.com/Ypologist/KryptoNyte/tree/ea1e7d13c75ae8ad53a772d4e12bcd21f79cd2b1/physical_design/asap7)
at `PD` and the [pinned library and tool settings](inputs.json).
Set `LEF` to the cell LEF, `ASAP7_OUT` to a fresh absolute directory
and `ASAP7_LIB` and `ASAP7_ABC` to absolute paths. The following
example runs the two Tag maps from the two generated RTL directories.
Drop the `if core != "tag"` line to repeat all 50 maps. Keep the
control and product directory names distinct even when the tops
have the same name.

~~~sh
export K PD LEF ASAP7_OUT ASAP7_LIB ASAP7_ABC
python3 -B - <<'PY'
import json, os, subprocess, sys
from pathlib import Path

p = json.loads(Path("replay/multipliers.json").read_text())
for core, pair in p["measurements"].items():
    if core != "tag": continue
    for side in ("control", "product"):
        point = pair[side]
        subprocess.run([sys.executable, "-B", Path(os.environ["PD"]) / "replay_point.py",
                        core + "-" + side, pair["top"], Path(os.environ["K"]) / point["rtl"],
                        "--sha256", point["rtl_sha256"], "--lef", os.environ["LEF"]], check=True)
PY
~~~

After all pairs finish, run `python3 -B replay_multiply.py "$ASAP7_OUT"`.
It compares the RTL fingerprints, tool inputs, netlists, area, endpoints
and timing results of all 50 maps. The reported repeat reused four
exactly matching control maps after checking those inputs again.

## Where the long runs save clocks

Use the [GU setup](../coremark/README.md) and the
[Tag+Z observer](../scalar_zmmul/README.md). Keep their output
directories separate. Check `gzu` and `gzu-validation` against
the same Spike records and five CRCs. Each has a 100-iteration
timer region. The instruction span is `end - begin`, while the
clock interval includes both edges, `last - first + 1`.
The repeat checked the entire retirement trace and all 53
published fields per input per machine, including the issue
and retirement histograms. Keep `code.bin`, `rtl.raw` and the full
`checked.json` produced by the current chapter observers in each
`gzu` and `gzu-validation` directory. The earliest Flow32 capture
predates three columns of helper counts. Use the full observer for
a repeat. From `Latex/chapter19` compare the fresh outputs with all
columns of the two original tables.

~~~sh
python3 -B check_repeat_gu.py "$FLOW_RUN" "$TAG_RUN"
~~~

[The second map](gu_pair.json) uses Flow32 at
[fb1eb6c](https://github.com/Ypologist/KryptoNyte/tree/fb1eb6c23da6850922701abad6aaea229e0b6487).
Its generated RTL matches the [original observer build](https://github.com/Ypologist/KryptoNyte/tree/7ba05d870f50da8f67d5b51426970c86813d23da)
after removing only the changed firtool version in the first line.
The other map is `tag.product` in [multipliers.json](multipliers.json).
The [time table](gu_pair_times.csv) uses the same pre-layout assumptions
as the short runs. Its rows partition the timer into clocks with zero
and with one or more retirements. A change in the first group can have
several causes. It does not by itself isolate the multiplier, branch
policy or a memory delay.

## Why the balanced recovery manifest changed

At [0d9c8ed](https://github.com/Ypologist/KryptoNyte/tree/0d9c8ed47efcd3dd569a5c15def31fdcacfe028f),
`balanced` uses two circular age masks. The two generated designs
differ beyond the firtool header. One computes a four-bit unsigned
subtraction. The other keeps the low four bits of a five-bit subtraction
with zero-extended operands. For each output bit i, only input bits
0 through i can affect that bit. Comparing these bits at the two
mask registers resolved the difference in the state-input graphs.

The structural check compared 53 ports, 11,963 register bits in 496
state vectors and 27,046 combinational cells per design. We also
checked every combination of the 16 head, 16 slot and 16 age-limit
values. A deliberately changed bit failed the check for each mask.
The [table tests](../test_replay_tables.py) independently compare
all 22 images, retirements and clocks with `combined`, before
estimating the suite time at each map's register period.

The stage comparison repeats Staged 1 and S1 through S3. The tests
check each program's image, instruction count and retirement digest,
then recompute the period at which S3 and S2 tie. DeepNyte and
Retimed have an additional invariant. They agree on the number of
clocks for **each** program. A change of mapped execution time in
that pair comes from the period alone.

## Why a reservation can precede a response

For [Jet64, Sprint64 and Trim64](load_retry.csv) the replay used the
[public two-chain fixture at 694c2bb](https://github.com/Ypologist/KryptoNyte/blob/694c2bb43ff7197509472a9ad234890b7392c25a/tests/sim/issue_study/lsu/retry.sh).
The CSV identifies each DUT revision. The fixture compares each run
with Spike and checks grants and retirements on eight loads. In its
tree set `LSU_BIN` to the absolute directory holding the three rebuilt
simulators. Set `OUT` to a fresh absolute path.

~~~sh
for core in jet64 sprint64 trim64
do
    LSU_OUT="$OUT/$core" bash tests/sim/issue_study/lsu/retry.sh "$core" || exit 1
done
~~~

From `Latex/chapter19` run `python3 -B check_load_retry.py "$OUT"`.
The check uses the mask on edge *t* to remove a selection on edge
*t* minus one in that lane. The events digest covers the execution
log. The stream digest covers each retired PC, instruction, register
and value in order. The example uses the first dependent load of
the even chain, at 0x80000028.

The first Sprint64 test at 60ea5fd rejected any early integer
selection. The [later test fixture at 2070d68](https://github.com/Ypologist/KryptoNyte/blob/2070d68571f918b95151a94b8162fcf544d46ab0/rtl/SpecuNyte/rv32i/src/test/scala/scabook/riscv/SpeculationSpec.scala)
checks the next register-read cancellation mask lane for lane.
We substituted only that test source for Sprint64. The generated
DUT still matched the original after the firtool banner. This
integer test and the two linked load chains are separate checks.

Rebuilding the fixture changed six characters in a temporary
object name in the ELF string table. Its load segments agreed.
We also ran all 18 cases with the exact archived ELF files,
checked by adding `--exact`. The two runs matched the earlier
signature, retirement trace, execution log and counter log in every case.

## Where the issue path becomes critical

In [mapping.csv](mapping.csv) the keys `drain1` through `drain6`
and `drain` denote D1 through D7. For the last four designs the
fresh `measurements_sha256` agrees across all 40 raw fields for
each of 22 programs. The full objects are keyed by program and
hashed as sorted, compact JSON. The [cycle and trace rows](runs.csv)
allow independent per-image checks of the published subset.

To recover [issue_paths.csv](issue_paths.csv) from those four map
directories, run `python3 -B replay_paths.py "$MAP_ROOT"` in
`Latex/chapter19`. The reader checks the exact mapped netlists
and endpoints against the receipt table. The first arc includes
clock-to-Q. The last arrival plus library setup gives the period
for the ideal clock. D5 and D6 have identical ordered cell records,
including the individual loads and fanouts. Their netlist hashes
differ. Keep the first maps in [the trial data](../trials.tex)
separate from this comparison.

## Two fusion experiments with the same D7 control

Use the hashes from [calls](../calls/controls.csv) and
[indexed loads](../indexed/controls.csv) to select all six linked
ELFs. The new runs used D7's verified generated input with each
experiment's observer. Follow [check_calls.sh](https://github.com/Ypologist/KryptoNyte/blob/135ffda3d12060430cae7f12e077cece6c5cf15d/tests/sim/check_calls.sh)
and [check_indexed.sh](https://github.com/Ypologist/KryptoNyte/blob/604564f28a0675ea3872e3ddcc3b45924fcb0adf/tests/sim/check_indexed.sh)
for the two memory settings and the per-instruction Spike checks.
Four initial GNU links produced different ELF hashes despite
identical `objcopy -O binary` output. Their file symbols included
object names. For the recorded comparisons we reran the simulator
on the exact archived ELF files. Both Clang links already matched.
All 30 signatures, cycle logs, retirement and execution files
matched the original bytes for the same core, link and wait setting.

[pairs.csv](pairs.csv) hashes each raw file and the counters from
the two directed study readers. The observation is compact,
sorted JSON with integers for counts. [pair_times.csv](pair_times.csv)
recomputes all times in microseconds. Keep these controls separate
from the 22 whole programs. For those, `fusion` and `fusion2`
use the call observer and `indexed` the indexed observer with
`D7_CALL_COUNTS=1` and the corresponding `window.py` entry point.
All three repeated the 40 architectural cases with and without
memory waits. Their clocks use the same mapping lock as D7.

For the eight D7 product rows, join the single Zmmul image in
`records.json` to `products/archive.csv` by core. The run must match
the image, every retirement (SHA-256 of the raw record stream), result
and cycles. Each build ran the 44 architectural cases both with and
without response waits. For `measurements_sha256` use the archive row
without core and design, keyed by `dsp_bench`, with the missing text
size as JSON null. See `archived_product_trace()` for types and encoding.
This single DSP image and the two optimization levels of the 21-program
source suite have different inputs and separate denominators.

## The first 100-iteration CoreMark comparison

Follow the [CoreMark procedure](../coremark/README.md) with the same
drivers and image files. The [check record](first100.json) locks the
observer, reference data, full-stream comparisons and physical design
points. Compare the generated RTL with the original after accounting
for the compiler banner. Tag and Scout run the identical C3 image.
Flow32 uses the Zmmul images. The 14 reference rows cover two input
sets for each of seven builds. The ten measured intervals cover the
eight performance rows (C3 on two cores) and two validation runs,
CU and GU on Flow32.

The per-run digest uses all 53 CSV fields as strings, sorted by key
with compact JSON separators. The timer uses the difference of the
retirement indices and the inclusive difference of the cycle numbers.
In [first100_times.csv](first100_times.csv), total_cycles and
total_retired include the harness. The time columns use timed cycles
except for full_ms, which uses total_cycles at the repeat register
period. Check with `python3 -B -m unittest test_replay_coremark`.

### A test assumption exposed by load steering

[Shelter64](https://github.com/Ypologist/KryptoNyte/commit/926372a2605062c9a98bf4d2c997625ba1134d0c)
reported both ordered addresses (0x80000100, 0x80000104) at
`PrivateLoadSpec.scala:140`. The expected list contained only the
second. The [test-only child](https://github.com/Ypologist/KryptoNyte/commit/515e38b0787cc56cb043626a6fe1651b10b3adc3)
distinguishes consecutive single requests from simultaneous requests.
Use the child test on the same hardware. Run
`bash tests/sim/check_window.sh shelter64` with the pinned build
tools. The repeat passed all nine tests, lint, directed executables
and 44 reference comparisons at each response setting. The checks
compare the selected port, relative grant times, ordered reads,
retirements and register writes. Absolute clocks in the example
come from the original trace.

## Row turnover

Use the D7 control and the Stream and Sustained snapshots with the
43 images in the retirement experiment. Compare each measured
dictionary with [suite.csv](../retirement/suite.csv) before computing
[the 129 time estimates](turnover_times.csv). The Stream and Sustained
measurement hashes use those CSV fields as strings, sorted by build
and program name, then encoded as compact JSON with sorted keys.
The original 22 programs use O1 plus one archived binary. Only the
other 21 have matching O3 builds. The signature checks cover all 43.
The independent and dependent controls, first 33 trace clocks and
ordered memory cases are locked in [turnover.json](turnover.json).
Their checks are separate from the workload totals.


## Shared issue and equal work

Keep the [original SMT tables](../smt/) alongside the
[repeated maps](smt/smt-timing.csv). The [hart](smt/smt-harts.csv),
[batch](smt/smt-batches.csv) and [work](smt/smt-work.csv) files
retain 202 jobs, 94 launches and 81 equal-work comparisons. The
suite at each hart count uses 22 homogeneous batches with weight
`4/H`. Each workload contributes four copies. Never count the
mixed batches again in that total. The separate Solo throughput
experiment changes the issue policy and has its own comparison.

Use [SimulNyte at d247306](https://github.com/Ypologist/KryptoNyte/tree/d24730626f61327635bdbbe1ccb16a15d9a96756/rtl/SimulNyte/rv32i)
and the D7 control in `mapping.csv`. Run `bash tests/sim/check_simul.sh`
and the 22-image study with the locked tools. The gate verified 240
single-active, 480 concurrent and 24 directed hart runs. The measured
batches used `tests/sim/issue_study/simul.py` and its `--verify-only`
entry point. Preserve the D7 reference, image manifest, simulator
binaries and build objects. Only the generated firtool version
line changes when comparing each hardware file with its earlier
version. The per-file hashes, map input hashes and netlist hashes
have different meanings. The [receipts](smt/receipts.json) record
each identity and both path boundaries.

Map the four designs with `replay_point.py` and the core view
as above. Use the [stage and activity procedure](https://github.com/Ypologist/KryptoNyte/tree/ab2616ddac0c43d09dc37c78735ab0850028b095/physical_design/asap7/smt)
for `budget.py` and `smt/pilot.sh`. Run the pilot in a tree containing
the matching simulator objects and generated RTL. Set `BOOK` to the
textbook Chisel root. Set `PD` to the pinned mapper directory,
`BUILD` to the SimulNyte `tests/sim/build` directory, `D7` to
the generated `drain` directory and `RTL` to the SimulNyte
`generated` directory containing `simul1`, `simul2` and `simul4`.
Use fresh paths for the outputs. From `Latex/chapter19` run

~~~sh
python3 -B replay/measure_smt.py --pd "$PD" --build "$BUILD" \
  --drain-rtl "$D7" --simul-rtl "$RTL" --results "$scratch/results" \
  --mapped "$ASAP7_OUT" --budgets "$scratch/budgets" \
  --liberty "$ASAP7_LIB" --lef "$LEF" --power "$scratch/energy" \
  --out "$scratch/repeated"
for table in harts batches work timing stages energy; do
  cmp "$scratch/repeated/smt-$table.csv" "replay/smt/smt-$table.csv"
done
python3 -B -m unittest test_replay_smt
~~~

[Stage coverage](smt/smt-stages.csv) accounts for every mapped
register. The [energy pilot](smt/smt-energy.csv) counts one driver
per cell plus every non-clock primary input. Count the remaining
pins independently from cell input multiplicities, output ports
and the clock. Check all sampled output values before using the power
report. This uses settled transitions and a common 2 ns clock for
two images only. Leave clock distribution, memory outside the core,
glitches and wire parasitics out of scope. The offline replay derives
all rate fields from the original, reverified counters and the new
maps, then checks the three file digests from the independent run.

## Repeat the issue and retirement probes

Start with the [original experiment](../throughput/README.md#reproduce-the-experiments)
and separate, freshly exported current builds. Use the exact source
revisions from that procedure for the drivers. Run each generator
as a separate `sbt "runMain …"` invocation. Passing several quoted
commands to the thin client in this installation passed the rest of
the line to the first generator. The width-one build succeeded but
the next Verilator invocation could not find the width-two design.
A missing design is a build failure, never a zero-cycle result.

Keep the five `checked-*` directories and the two `jobs-*`
directories. Use the original six cadence cases and include every
active-hart count from one through the hardware limit. The 210 cases
yield [252 sampled clocks](../throughput/edges.csv),
[28 per-hart histograms](../throughput/harts.csv) and
[126 scalar loss records](../throughput/loss.csv).
The [collector](measure_cadence.py) reconstructs those files from
the cycle logs and checks their bytes against the first edition.
The [receipts](cadence/receipts.json) include hashes for both
43-program single-hart sets and all 56 shared job records. Each
single-hart comparison includes the result, image and retirement
digests, work, clocks, issues, full-window cycles and redirects.
The wider scalar workload sets are outside this particular check.

For the eleven [maps](cadence/timing.csv), use the specified CPU
source commit for each entry in `points`. Credit64 is the `retimed`
control. The others use the entry name as the generator selection.
Use the chapter's locked map and STA procedure, then run
`python3 "$PD/budget.py" "$MAPPED/$name" "$BUDGETS/$name"`
on each netlist with the same Liberty. Save a local JSON object named
`locations.json` mapping each name to an array containing its source
commit and the absolute directory with the generated core files.
From `Latex/chapter19` run the following with an unused output path.

```bash
python3 -B replay/measure_cadence.py --work "$W" --mapped "$MAPPED" \
  --locations locations.json --budgets "$BUDGETS" --pd "$PD" \
  --liberty "$ASAP7_LIB" --lef "$LEF" --out "$OUT"
for f in timing.csv stages.csv receipts.json; do
  cmp "$OUT/$f" "replay/cadence/$f"
done
python3 -B replay_tables.py --check
python3 -B -m unittest test_replay_cadence
```

The comparison reconstructs the first RTL digest after changing
only the firtool banner in memory. The SMT lab hashes the map's
file list in its stored order. The cadence lab sorts the same list
by filename. Check both hashes against their pair on the **same**
map receipt before comparing the stage budgets. The
[422 register groups](cadence/stages.csv) partition the flops
within each map. The per-group maxima are parallel constraints
and should never be added.

[Batch estimates](cadence/concurrent.csv) count each batch at its
last completion. Sum batch lengths only across the barrier.
The [individual service estimates](cadence/service.csv) count from
each batch's own launch. A one-context estimate uses the job on
the corresponding one-context machine, including its own clock.
See the four-job list and the separate homogeneous copy tests in
the [chapter](../../04_19_4o_cadence.tex).

## Compare clocks at a fixed boundary

Run `python3 -B replay_tables.py --check` and `python3 -B -m unittest
test_replay_clocks` from `Latex/chapter19`. Omit `--check` to regenerate
[clock_pairs.csv](clock_pairs.csv) and the [worked panel](clock_rows.tex).
A record in this index means that the same configuration has two
whole-core maps. Use the workload files for retirement and timer evidence.

[clock_sources.csv](clock_sources.csv) selects the first record by
table and key. For `records` use `designs` in [records.json](../records.json)
and subtract the reported setup slack from 1,000 ps. For the other nine
groups use `timing.csv` in that directory. DeepNyteFp's first hashes
come from [provenance.json](../deepfp/provenance.json). Use the named
preset at the indicated KryptoNyte source revision except for the
introductory textbook builds from `ad48cd6` in this repository.
The corrected one-step multiplier has its own KryptoNyte revision.
Swift C also needs the recorded [page-selection patch](../lsu/page-select.patch).
The key `credit64` preserves the retimed control in the register-count
experiment. It shares a family with the later credit designs.

The repeats reuse the 51 receipts in [mapping.csv](mapping.csv), the
11 maps in [cadence](cadence/receipts.json) and [DeepNyteFp](fp.json).
[clock_additions.csv](clock_additions.csv) supplies the remaining 66.
The checker reconstructs each `receipt.json` using the mapped input
hashes in [inputs.json](inputs.json), the top, RTL manifest and measured
fields. It checks the digest of that file, including field order,
units, both endpoint pairs, hold slack, cell count and area. Preserve
the source's own manifest convention when verifying earlier hashes.
The mapped netlist hash identifies a specific output of the toolchain.

The comparison column describes checks made before accepting the new
RTL. In 118 cases removing the generated compiler banner recovered the
original logic text. Balanced required a bit-level graph comparison of
a width change in unsigned subtraction. The low bits depend only on
operand bits through that position. Carry64 and Launch64 changed local
wire names. Prefix and seven later controls expanded static bit
selections. The changes column counts those renamed wires or expanded
selections, as applicable. Do not infer equivalence for another build
by deleting arbitrary differences. Digest checks here identify the
observations. Check new RTL independently.

Among these 129 pairs, only 15 have identical reported register
launch and capture names on both maps. Different endpoint bits need
not imply different functional units. Six repeats contain two fewer
mapped flops. The [legacy comparison](legacy/maps.csv) and the
[additional multiplier settings](multipliers.json) separately cover
four and 25 more configurations. Together these give 158 distinct
new netlist hashes. No clock was assigned to the cached pipeline,
four-thread barrel, Braid64 or Knot64 measurements without a prior
whole-core map.

## Repeating the stage budgets

Use [capture_summary.csv](capture_summary.csv) to find the limiting
capture group of each of 35 processors. This comparison uses two sets
of mapped register timing reports. Every register has one destination
group in each set. A group is a collection of endpoints and may span
several RTL stages. We do not add the maxima of unrelated groups.

1. Keep the first ten `stages.csv` tables listed in
   [replay_budgets.py](../replay_budgets.py). The 214 repeated rows in
   overlapping studies agree in every field. There are 1,509 distinct
   design/group pairs on the first maps.
2. Run the verified [budget report](https://github.com/Ypologist/KryptoNyte/blob/54c145921222b6938016a8adc598b291c247d5b2/physical_design/asap7/budget.py)
   on each repeated map. Set `ASAP7_LIB` and use the same `sta` and SDC
   as for the unrestricted report. Run `python3 -B "$PD/budget.py"
   "$mapped" "$fresh"` and `cmp "$mapped/r2r.rpt" "$fresh/r2r.rpt"`.
   Check that the destination lists partition the keys of `registers.json`.
   Prepend each processor key to its `budget.csv` rows. The 422 rows
   in [cadence](cadence/stages.csv) and 1,083
   [additional rows](new_stages.csv) cover 1,091,284 flip-flops.
   The group maxima reproduce the register periods from the unrestricted
   reports. Eleven processors change limiting groups.
3. Group names can reflect equivalent RTL names for one net. In four
   maps the name `atFinish` drops out of the new group list. Both
   `atFinish` and the first registered product tag sample `x`.
   In Local C, the old counts for `atFinish`, `partial` and `tags`
   sum to 84 + 1,256 + 720. The new counts sum to 0 + 980 + 1,080.
   The processor still has 26,393 mapped flip-flops. Do not treat the
   missing group as a pipeline cut.
4. [Product selection](new_select.csv) is an additional diagnostic
   report. Run the [window query](https://github.com/Ypologist/KryptoNyte/blob/54c145921222b6938016a8adc598b291c247d5b2/tests/sim/issue_study/d7mul/window_paths.py)
   on Flow32, Flow64, Pair (MUL) and Pair64. For Local C run
   [product_path.tcl](https://github.com/Ypologist/KryptoNyte/blob/54c145921222b6938016a8adc598b291c247d5b2/tests/sim/issue_study/d7mul/product_path.tcl)
   from the fresh budget directory with `design` set to the absolute
   map directory. For Local A and B, use a copy of the query at the
   same depth and replace `[registers products-chunks.cells] [registers
   products-carry.cells]` by `[registers products-last.cells]`. Keep
   `products-high.cells`, `results.cells` and the same constraints.
   Check all four lanes in each source list. Extract `select.rpt` with
   `budget.extract`. The selected path cannot exceed the longest
   path ending in that result group.
5. Run `python3 -B -m unittest test_replay_budgets` in `Latex/chapter19`.
   The [FIR pilots](../products/pilots.csv) give whole-program clocks.
   The [BTB records](../targets/suite.csv) pair each image, retirement
   digest and cycle count. These are two different experiments.

## Rechecking compiler settings

The [compiler receipt](compiler.json) covers 64 full image pairs, two
independent ADDI streams, the fixed FIR report and six short CoreMark
runs. [compiler_programs.csv](compiler_programs.csv) and
[compiler_totals.csv](compiler_totals.csv) keep the clock boundaries,
retired counts, clocks and estimated microseconds together. The printed
21-program totals convert microseconds to milliseconds. Compare the
compiler settings within one processor. The RV32I builds share
instruction streams across the one-wide core, D7 and Tag.

Follow the [ILP instructions](../ilp/README.md) with the new locked
hardware build. The [one-wide](clock_sources.csv) and `drain` (D7)
simulators use the regenerated objects. The observer source, including
the simulator headers, is from
[a370ba8](https://github.com/Ypologist/KryptoNyte/tree/a370ba8563f48f5fc7e0ff58330d4e63d11dd81c/tests/sim).
With `ISSUE1` pointing to the rebuilt one-wide simulator and
`$SIM/build/drain_obj` identifying the rebuilt D7 objects, use a fresh
`W`. Keep the compiler and workloads fixed. Clang, LLD and llvm-objcopy
are version 21.1.8. The first unroll trial matches the O3 binaries.
The U builds are separate. Leave Python assertions enabled.

~~~sh
# D is the absolute path to Latex/chapter19.
(cd "$D/ilp" && bash build.sh && python3 -B replay.py --sanity && python3 -B replay.py)
WORK="$W" python3 -B "$D/d7audit/fir.py"
cmp "$D/d7audit/fir.csv" "$W/dsp/fir.csv"
~~~

The runner checks the one-wide trace before the D7 run reuses its
stream file. Both must match the recorded SHA-256 for that build.
Spike checks retired count and result. The RV32I interpreter checks
every architectural record. The D7 observer also checks the issue,
stall, branch, memory and retirement counters. The archived DSP image
has no O3 or U counterpart. It and the generated FIR controls stay
outside the 21-program comparison.

For the six CRC-checked runs use a separate directory `SHORT`.
Set `SHORT_SIM` to the [weighting experiment's](../ilp/WEIGHTING.md)
simulator directory with its three original driver file hashes and
rebuilt Tag and Flow32 binaries. Its collector also prints the hashes
of the generated modules. These runs use the same one-iteration
inputs on both processors. The Zmmul images and retirement hashes
differ from RV32I. Here Spike checks each architectural effect.
The collector checks arguments at the silent print routine.

~~~sh
W="$SHORT" SIM="$SHORT_SIM" python3 -B "$D/ilp/coremark.py"
cmp "$D/ilp/coremark.csv" "$SHORT/coremark.csv"
python3 -B "$D/replay/measure_compiler.py" "$W" "$SHORT" "$OUT/compiler.json"
cmp "$D/replay/compiler.json" "$OUT/compiler.json"
(cd "$D" && python3 -B -m unittest test_replay_compiler)
~~~

Run the two experiments before collecting. The last command that
reads external run folders rechecks the saved traces, log counters and totals.
It cannot substitute for the original simulators and reference checks.
For example, a successful final store alone cannot establish a correct CRC.

## Throughput, window and the second timing boundary

Use the eight source revisions and presets from [clock_sources.csv](clock_sources.csv).
The key distinguishes the three revisions named `mul4`. Build each simulation
separately with the matching top, generated Verilog and original driver.
The brief names below refer to the keys, even when the preset name differs.
Use the [product driver](https://github.com/Ypologist/KryptoNyte/tree/5a1b19780fb31c67d67dc67eedb1e6c5d525cb48/tests/sim/issue_study/d7mul)
at that revision for all comparisons. Follow its build and run instructions
for the original verified input tree (`SHARED`) with 45 Zmmul cases.
Do not rebuild one case differently for different cores.

Set `DRIVER` to the product driver directory, `D` to the absolute path of
`Latex/chapter19`, `BIN` to the directory with the eight simulators named
by key, and `OUT` to a fresh, writable directory on a filesystem with symlinks.
Every comparison checks the whole retirement hash. For FIR and the DSP
image the driver also compares retirements directly against the saved
Spike log. The pilot selector includes both builds of each C program and
one archived DSP. Use only these seven cases for each of A and B.

~~~sh
set -e
mkdir -p "$OUT/tmp"
c++ -std=c++17 -O3 -Wall -Wextra "$DRIVER/check.cpp" -o "$OUT/check"
for key in d7mul mul4a mul4b mul4 mulflow muladd flow64 pair64; do
  run=(python3 -B "$DRIVER/compare_lanes.py" "$SHARED" "$OUT/$key"
       "$BIN/$key" "$OUT/check" --tmp "$OUT/tmp" --jobs 1)
  "${run[@]}" --select dsp coremark dhrystone fir
  case "$key" in
    mul4a|mul4b) ;;
    *) "${run[@]}" --resume ;;
  esac
done
python3 -B "$D/replay_products.py" "$OUT" --save "$OUT/checks.json"
(cd "$D" && python3 -B -m unittest test_replay_products)
~~~

Compare `cases` and `digest` in each entry with [product_checks.json](product_checks.json).
The digest covers the canonical JSON by build and program, including
architectural and event counters, cycles, program and trace hashes.
The separate `sim` field identifies the host executable, which can vary
with a rebuild. Omit `--save` to require all three fields to match.
[product_programs.csv](product_programs.csv) keeps 284 whole runs and
16 FIR kernel intervals distinct. [product_batches.csv](product_batches.csv)
uses each C build of the 21 common benchmark programs once. Multiply
the indicated period in ps by the RTL clock count and divide by a million
for microseconds. No pilot contributes to that sum.

## Check the D7 counterfactuals separately

Using `W` from the compiler replay above, keep the original images and
traces. Build the model in that directory. We first ran the DSP row as
a separate check, then the other 42 rows. The complete commands are

~~~sh
cd "$D"
c++ -O3 -std=c++17 -Wall -Wextra d7audit/d7.cpp -o "$W/d7"
python3 -B taxonomy/check_direction.py "$W/d7"
python3 -B d7audit/replay.py "$W"
python3 -B taxonomy/direction.py "$W" "$W/direction.csv" --jobs 1
python3 -B taxonomy/direction.py "$W" "$W/joint.csv" --joint --jobs 1
cmp taxonomy/direction.csv "$W/direction.csv"
cmp taxonomy/joint.csv "$W/joint.csv"
~~~

For each of the 43 image and build combinations, the repeat checked
cycles, retirements and redirects for 38 D7 settings (1,634 records)
and every emitted counter for the stock setting. The eight direction
and five joint policies reproduced all 344 and 215 rows respectively.
These are trace-model checks. Only the RTL measurements supply clock
counts for physical time comparisons.

## Checking the GU timer against the stream

[gu_checks.json](gu_checks.json) retains a digest of each published counter
row and separate hashes for the rebuilt observer, `verified.json`, `meter`
and `rtl.log` on that repeat. [gu_intervals.csv](gu_intervals.csv) contains
the matched cycle counts and estimates for 53 designs. The original
[GU reference table](../coremark/references.csv) identifies the GCC 14.2
`-O3 -funroll-loops` images, the two inputs and every CRC. Each whole trace
has a different length from its measured portion. The performance stream
contains 27,865,900 architectural records, of which 27,853,338 are timed.
The validation counts are 27,893,064 and 27,880,413.

Use the revision and preset for each measured case from
[clock_sources.csv](clock_sources.csv) and its family's source manifest.
For the two unmapped controls follow [the supply study](../supply64).
Run the original observer on the rebuilt machine. Set `SIM` to that tree's
`tests/sim`, `W` to a fresh observer build directory, `GU` to the two
reference directories and comparator from the original
[100-iteration study](../coremark), `D` to `Latex/chapter19` and `OUT`
to a separate result directory. Use the family directory containing
`observed.csv` and the case's exact key and preset as `family`, `core`
and `mode`. For example, for Span64 use `packed64`, `span64` and
`span64` respectively. From the exported processor tree

~~~sh
set -e
export SIM W
mkdir -p "$OUT/$core" "$W"
case "$family" in
  ports|lsu|carry64) bash "$D/coremark/observer.sh" "$mode" ;;
  retime64) bash "$D/packed64/observe.sh" "$mode" ;;
  *) bash "$D/$family/observe.sh" "$mode" ;;
esac
sha256sum "$W/bin/$mode" > "$OUT/$core/driver.sha256"
for key in gzu gzu-validation; do
  case "$core/$key" in rapid/gzu-validation|swift/gzu-validation|paced/gzu-validation) continue ;; esac
  python3 -B "$D/lsu/coremark.py" "$GU" "$OUT" "$core" "$key" --sim "$W/bin/$mode" --stream
done
sha256sum --quiet -c "$OUT/$core/driver.sha256"
~~~

The driver compares the full stream against Spike as the simulator writes
it, including CRC checks against the saved reference. This avoids keeping
another full trace. Only after the 103 cases pass, run

~~~sh
python3 -B "$D/replay_gu.py" "$OUT" --save "$OUT/gu_checks.json"
(cd "$D" && python3 -B -m unittest test_replay_gu)
~~~

Compare each `digest` to the recorded one. The `driver` field identifies
the host executable, which can vary across builds. Omit `--save` for an
exact comparison including the file and executable hashes.

The first attempt to compare Braid64 looked for the whole-run fields in
the timer record and stopped. The unchanged run had already passed its
retirement comparison. Rechecking its saved log with the same observer
hash and separate field sources recovered it. `whole_` fields come from
`rtl.log`. Optional port counters absent from the original log stay blank.
For packed designs before Span64 the original collector defines `linked`
as zero because they lack the operation. No missing measurements inherit
a successor's value. The test distinguishes the half-open instruction
interval from the inclusive first and last clocks. It also checks the
weighted issue and retirement histograms against grants and timed work.

## Measuring both read ports

Use the [early load experiments](../lsu/README.md) and
[combined load, store and branch experiments](../ports/README.md)
with the original [45-image control](../products/flow/flow.csv).
Build the matching DUT in [clock_sources.csv](clock_sources.csv). Run
the original full-stream checker before collecting. The six early
settings compare Rapid B, Swift B and Paced B with their own corrected
fallbacks. The other nine settings progress from Pstack to Pfinish.
The external RAM is outside all the reported core maps.

The first Ptag fixture failed in the observer. The earlier monitor
lacked `rob_block`. The three whole-program pilots had already
passed. Link the final port driver at
[13e0c99](https://github.com/Ypologist/KryptoNyte/commit/13e0c991d6ea807145d9cf48bda5e09c4a606e56)
to the verified RTL as prescribed in the port study. This repeat
keeps separate `current-driver` directories for Ptag, Plink, Pqueue,
Ptwin, Pslice and Pburst. All 68 recorded Ptag fields matched on
the three controls with both observers. For the early B wait tests,
use the [9d53031 adapter](https://github.com/Ypologist/KryptoNyte/tree/9d53031/tests/sim/issue_study/lsu)
and the same B RTL. Reuse neither a successor's RTL nor its clock.

For each key `k` put the original [suite](../lsu/README.md) output
tree (with `checked.json` and `rtl.log` per case) under
`$R/$k/suite/$k` and the original FIR records under `$R/$k/fir`.
Put the joint Flow32/B wait result in `$R/wait-tests/micro.csv`.
Keep the other wait results under `$R/$k/micro` and the nine
`cumulative.csv` and per-cycle witnesses under `$R/$k/probes/$k`.
For the six separately linked observers replace the first `$R` in
the per-key paths by `$R/current-driver`. From `Latex/chapter19` run

~~~sh
python3 -B replay_access.py "$R" --save "$R/access_checks.json"
python3 -B replay_tables.py --check
python3 -B -m unittest test_replay_access
~~~

Compare `fields` and `fixtures` against [the repeat](access_checks.json).
Omit `--save` to require the raw file hashes as well. The first
command checks [the original counters](../ports/hardware.csv),
reads both physical response signals and reconstructs the eight
Pfinish trace rows. The 364 fixture rows include multiple views
of the same runs. They comprise 192 wait rows, 30 numerical FIR
checks, 108 port probes, 14 filter intervals with port counters,
12 response summaries and eight individual loads.
[Programs](access_programs.csv) records each complete run once,
including DSP and FIR. [Batch estimates](access_totals.csv)
include only the same 21 programs at each optimization level.
The two compiler settings have different instruction streams.

## Branch targets, recovery, bypass and physical names

The [per-program repeat](branch_programs.csv) joins five original
tables on processor, build and program. The [totals](branch_totals.csv)
use the 22 original images or the 21 O3 rebuilds. Only the former
has `rv32i_bench`. Each table entry prices the observed cycle count
at both register and all-path periods in the two mappings. Times in
the CSVs are microseconds, including the totals. These tests use the
complete RV32I programs, without the later GU100 timer marks.

* [Target selection](../targets/suite.csv) contains BTB-D (`btb`),
  BTB-F (`btbif`), Both (`ras`), RAS (`stack`) and Ahead. Fetch
  timing changes in the BTB pair leave every logged counter equal.
* [Repair](../repair/suite.csv) counts tentative redirects separately
  from mistakes on the retiring path. Include canceled repairs in
  redirect traffic and exclude them from retired misses.
* [Bypass](../throughput/suite.csv) and [name supply](../names/suite.csv)
  reuse Ahead, Retimed 64 (`credit64`) and Credit. Require identical
  shared fields before combining the views. Sum each program only once.
  Sustained and the SMT controls have separate repeat records.
* [Blocks](../blocks/suite.csv) keeps preview counts blank where
  Tandem has no preview logic. Check that no preview event was logged.

Use the CPU revision and simulator preset in [clock_sources.csv](clock_sources.csv)
for each key. Retimed 64 selects `retimed`. For Prefix use the explicit
`prefix` preset in `8a8f610`. An initial attempt selected Checkpoint
and failed the hardware identity check. Equal cycle counts would have
missed the error. Keep each preset's simulator separate. Use the
[observer](https://github.com/Ypologist/KryptoNyte/blob/54c145921222b6938016a8adc598b291c247d5b2/tests/sim/issue_study/retirement.py)
with the original [image and trace manifest](../ilp/observations.csv).
The observer hashes every 28-byte retirement in order and checks
the result, stream length and retirement histogram. From `Latex/chapter19`
use `R` for an empty results directory, `SIM` for the selected executable
and `IMAGES` for the tree of original O1 and O3 binaries. Run the capture
once per key `CORE`, then verify the collection.

~~~sh
PYTHONPATH="$CPU/tests/sim/issue_study" python3 -B replay_branch.py "$R" \
  --capture "$CORE" "$SIM" "$IMAGES"
python3 -B replay_branch.py "$R" --save "$R/branch_checks.json"
python3 -B replay_tables.py --check
python3 -B -m unittest test_replay_branch
~~~

Compare `measurements` (all counters and image identities) and `fields`
(the joined chapter columns) with [the repeat](branch_checks.json).
Executable hashes can differ across hosts. Without `--save` the checker
also requires identical executable and log fingerprints. To check the
published tables alone, use just the last two commands.
