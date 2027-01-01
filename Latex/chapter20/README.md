# SummitNyte laboratory

[The matched toolchain study](replay/README.md) checks the serial
harts and isolated arithmetic and translation units. It keeps the
original tables and separates internal from unrestricted delays.

[The two-hart comparison](pooled/README.md) in v1.58.0 measures
elapsed clocks and individual progress for two copies of the
same 100-iteration workload.

[The single-hart comparison](guests/README.md) in v1.57.0 checks the
training rule across 22 whole programs and compares the published
one-hart CoreMark intervals on identical executables.

[The isolated timing lab](blocks/README.md) in v1.56.0 follows the
register and port paths in twelve modules of the same Cairn10 build.

[The two GU100 intervals](intervals/README.md) in v1.55.0 measure the
training rule on both full CoreMark guests.

[Cairn10](cairn/README.md) in v1.54.0 compares two ways to choose
which retiring branch trains each history predictor.

[Fjord10](fjord/README.md) in v1.53.0 follows scalar floating-point
loads and stores from dispatch through forwarding and retirement.

[The 22-image comparison](suite/README.md) in v1.52.0 reconciles the
retirement slots on two cumulative configurations.

[Harbor10](harbor/README.md) in v1.51.0 measures successful transfers and class
competition under shared issue and complex integer limits.

[Cove10](cove/README.md) in v1.50.0 compares two and six positions for selected
standard round operations within a shared cluster.

[Delta10](delta/README.md) in v1.49.0 counts half-precision elements,
flag observations and occupied arithmetic positions separately.

[Horizon10](bypass/README.md) in v1.48.0 compares mandatory ahead lookup
with live fetch and an empty-queue fallback.

[Rapids10](rapids/README.md) in v1.47.0 separates product recurrence from
independent start bandwidth and checks variable divider intervals.

[Basin10](basin/README.md) in v1.46.0 measures the effect of admission
credits across two physical window sizes.

[Shoal10, Inlet10 and Estuary10](estuary/README.md) in v1.45.0 share six
arithmetic paths and test late delivery of a fused addend.

[Atlas10](atlas/README.md) in v1.44.0 tests translated fetch, read and write access,
physical aliases and precise timer boundaries.

[Brook10](brook/README.md) in v1.43.0 compares stride and producer--consumer
prefetching on directed probes and two verified GAPBS traversals.

[Tide10](tide/README.md) in v1.42.0 tests selective load validation across
unknown store addresses, late faults and intervening writes.

[Weave10](weave/README.md) in v1.41.0 schedules two dependent shifts together
while preserving both retirement positions and the intermediate value.

[Terrace48](sv48/README.md) in v1.40.0 compares four-level translation and
the retained Sv39 control. These guests run on the precise hart.

[Reach8 and Reach10](reach/README.md) in v1.39.0 separate instruction
supply from downstream width and count repeated decode attempts.
[Grove8](grove/README.md) in v1.38.0 compares local prediction, tagged
histories and statistical correction. It separates the immediate-update
model from fetch, training and recovery in clocked RTL.
See [Fold8](fold/README.md) for v1.37.0. It uses independent
switches for ready register copies and known constants, and measures
their interaction with the preceding store-name experiment.
See [Relay8](relay/README.md) for v1.36.0, the separate last-value and
predicted-store tests, the operation-rate audit and their combined control.
[The two lineages](../lineage/README.md) record the predecessors and forks.
See [Confluence](confluence/README.md) for v1.35.0, the shared eight-slot
SMT comparison and first-probe accounting.
See [Terrace](terrace/README.md) for the v1.34.0 memory hierarchy,
controlled bank tests and the Linux user-mode timer.
See [the cumulative four- and eight-wide window](crest/README.md) for the
v1.33.0 comparison, guard tests and reproducibility instructions.

The following revisions identify the earlier stages of the study. The experiment uses standard RV64GC
encodings, the LP64D ABI and a shared source corpus rebuilt for this target.
Keep the RV32 study separate. NVIDIA's [Olympus optimization guide](https://docs.nvidia.com/olympus-cpu-core-software-optimization-guide-dp12531-001v0-7.pdf)
and [Vera guide](https://docs.nvidia.com/dccpu/vera-perf-tuning-guide/vera-cpu-and-superchip.html)
supply the public resource comparison. Our ROB size, widths, pipeline cuts,
scheduler, predictors, cache model and latency choices are independent.

## Inspect the earlier revisions

Use separate clean checkouts. A test-only change on a lower branch
need not be present in the checkout used for a later hardware experiment.
Keep control tests, protection tests and the timing driver at the linked
revisions. Do not infer source identity from a branch name.

| Design | Implementation | Generator preset | Local log stem |
|---|---|---|---|
| Control | [0eeb618](https://github.com/Ypologist/KryptoNyte/tree/0eeb6189cfb19bdd1b9b75f8fbc5edd342db0f0a) | hart | ctl |
| Cut | [582df2b](https://github.com/Ypologist/KryptoNyte/tree/582df2b3dd81f9c2f1c093acfeec628a9afb326c) | piped | piped1 |
| Capture | [f3b8e12](https://github.com/Ypologist/KryptoNyte/tree/f3b8e129cc121784341186546d9a1036938cb9b1) | flight-hart | ctl3 |
| W160, W320, W640 | [6e851e5](https://github.com/Ypologist/KryptoNyte/tree/6e851e54b5b4065b51e68991e5988454fe81d273) | small, wide, large | small, w2, large |
| Cache | [fccd777](https://github.com/Ypologist/KryptoNyte/tree/fccd777af02b52c540caac32c057196ec56997b3) | hierarchy | hierarchy-2 |
| Six | [582df2b](https://github.com/Ypologist/KryptoNyte/tree/582df2b3dd81f9c2f1c093acfeec628a9afb326c) | six | six1 |
| Flight | [f3b8e12](https://github.com/Ypologist/KryptoNyte/tree/f3b8e129cc121784341186546d9a1036938cb9b1) | flight | flight-1 |
| Paired | [07894bd](https://github.com/Ypologist/KryptoNyte/tree/07894bda39d853242c6631df0bb0b8dafb39e030) | paired | paired-1 |
| Split | [b568215](https://github.com/Ypologist/KryptoNyte/tree/b568215567d2f9291fdd46c6d8b4bb1701822b89) | split | split |
| ReadPair | [c6e588b](https://github.com/Ypologist/KryptoNyte/tree/c6e588b799e3e8bd6ed3a1efadb1f8d1115a52a2) | read-pair | r2 |
| Guarded and Guarded Twin | [bbb7d56](https://github.com/Ypologist/KryptoNyte/tree/bbb7d561fb5ee3aee912112df6c1dee695219df7) | guarded, guarded-twin | guard, separate SMP tests |

The [control and image builder](https://github.com/Ypologist/KryptoNyte/tree/cbaa4b78ea8755d3b45014d5e6630780af0a1cad/tests/sim/summit)
provides the generator dependencies, ACT3 manifest selection, historical
source digests, compiler flags and firmware recipe. Use its checked LP64
port, including the CRC gate. The one-iteration CoreMark case is for
correctness and whole-program work only. The original pointer-width
mistake and the deliberate matrix-CRC mutation are excluded.

The [protected control](https://github.com/Ypologist/KryptoNyte/tree/ed55c461bc3db7efa5d2e9a575a90b683be87d45/tests/sim/summit)
covers locked first-match permissions. The [speculation and arithmetic tests](https://github.com/Ypologist/KryptoNyte/tree/8792ce02a010073bf01adf176ca914406b6f2f20/tests/sim/summit)
include recurrence, branch, rollback, wait-state, memory-order and bank
probes. The [protected window](https://github.com/Ypologist/KryptoNyte/tree/c13ffec96edd4659d3d4f36f9d3bb5b709be5b2b/rtl/SummitNyte/rv64gc)
adds a whole-aperture admission check. See also the
[cache port tests](https://github.com/Ypologist/KryptoNyte/tree/87e26066acb7f774dfd22bded9b1ce9056361222/tests/sim/summit),
[changed-jump and prediction tests](https://github.com/Ypologist/KryptoNyte/tree/d7aeae875582492a34ab1d073849873fc43047a5/tests/sim/summit)
and [arithmetic acceptance experiments](https://github.com/Ypologist/KryptoNyte/blob/c19ae3233145753037a518991dda02d91aaae489/tests/sim/summit/EXPERIMENTS.md).
Run the scripts from the repository
root. Choose the executable in the generated preset's build directory.
The simulation testbench did evolve across revisions. A new executable
must reproduce both the output and the retirement boundary before
comparison.

## Rebuild the measured cohort

Set ROOT to a fresh absolute output path. Use a separate writable scratch
directory for each mapping. Use the control builder with
`--output "$ROOT/experiments/workloads"`. Point SIM at one absolute
Verilator executable and STEM at its log stem above. Build the 22
unchanged ELFs and their Spike logs once. Reuse those files across all
configurations. In this Bash fragment fresh reference logs are named ref.

```bash
set -euo pipefail
for d in "$ROOT"/experiments/workloads/*; do
  test -f "$d/code.elf"
  (cd "$d"
    if test ! -f ref; then
      sha256sum code.elf > elf.sha256
      spike --isa=rv64gc --priv=msu -m256 --log-commits --log=ref.tmp code.elf
      mv ref.tmp ref
    fi
    sha256sum -c elf.sha256
    opts=()
    if [[ $STEM == hierarchy-2 || $STEM == r2 ]]; then opts=(--harts 1 --latency 8); fi
    "$SIM" --elf code.elf --cycles 500000000 --spike ref "${opts[@]}" \
      > "$STEM.out" 2> "$STEM.log"
  )
done
```

The simulator compares PC, mode, raw instruction, destination class and
number and the value written until the first successful mailbox store.
It does not log every CSR change or data access as a separate reference
event. Faults, flag checks, memory signatures and output checks are
additional gates. The collector permits only the known Dhrystone
epilogue and polling after completion. The calculated IPC includes
reset, setup and verification through that store. Speculative counters
can include younger work. Blank fields mean that a counter was absent.

Use the [mapped timing recipe](https://github.com/Ypologist/KryptoNyte/tree/d7aeae875582492a34ab1d073849873fc43047a5/physical_design/summitnyte)
with [the shared flow](https://github.com/Ypologist/KryptoNyte/tree/19f9676a96113524b77ecbbfc297451db99dc6c4/physical_design/asap7).
Use the same check.sh with the RTL from each measured revision. Use the relative
mapping directory from DESIGNS in [evidence.py](evidence.py) under ROOT.
Timing uses Yosys 0.52, ABC and OpenSTA 3.1.0. The ideal 1,000 ps clock,
50 ps input transitions, zero external delays, 2 fF output loads and
ASAP7 RVT TT at 0.70 V and 25 C are shared. R2R includes clock-to-Q,
mapped logic and setup. Report the worst overall path separately.
There are no extracted wires, memory macros, propagated clocks or
physical closure in these estimates.

## Regenerate and check

Run from this directory. Use a scratch copy to collect a new experiment.
The first three commands need the local logs and netlists. The remaining
commands need only the checked-in CSV files and standard Python 3.

```sh
python3 evidence.py "$ROOT"
python3 evidence.py "$ROOT" --units-only
python3 evidence.py "$ROOT" --interfaces-only
python3 compare.py
python3 validate.py
```

- [runs.csv](runs.csv) records individual runs. For width histograms,
  field k counts clocks with exactly k grants or retirements, starting
  with k equal to zero. A status signal such as issue-queue backpressure
  can coincide with several other signals.
- [mapping.csv](mapping.csv) holds cell count, cell area in square
  micrometres, periods in ps, endpoints and mapped netlist hashes.
  Cell counts include physical Liberty instances. The separate scope_info
  column counts Yosys bookkeeping records. For Flight, subtracting 170
  records from 4,675,158 gives 4,674,988 cells. The combined Liberty
  library produces OpenSTA warning 1212 about timing groups from output
  ports. No path was excluded to improve the reported results.
  [paths.csv](paths.csv), [paths-six.csv](paths-six.csv),
  [paths-flight.csv](paths-flight.csv) and [paths-paired.csv](paths-paired.csv)
  group captures by function. Each row is a different maximum. Run the
  endpoint collection and budgets.py from the timing recipe to regenerate.
  [units.csv](units.csv) lists separate component measurements.
- [rates-flight.csv](rates-flight.csv) and [rates-split.csv](rates-split.csv)
  come from rates.py with the corresponding direct simulators. Gap
  histograms use count x interval in clocks. The independent rate uses
  the 63 first-to-first intervals. Each matched count includes setup,
  checking, the independent body and the dependent chain.
- [ports.csv](ports.csv) comes from ports.py with four cache presets.
  Its Control label means the hierarchy preset. The full-suite control
  instead denotes the serial direct hart. Each stride has its own binary.
  The full column counts clocks with four retiring loads and two retiring
  stores inside the repeated body. The second hit is available for reads
  only. The backing monitor checks every accepted store separately.
- [times.csv](times.csv) and [summary.csv](summary.csv) use microseconds
  per image and milliseconds per complete suite respectively. The primary
  mapped_us and mapped_ms columns use the registered period. Names starting
  with all_ use the longest path including ports, under the same constraints.
  A 1,000 ps constraint is a query, with no claim that setup passed. The
  aggregate IPC divides total retirements by total cycles. The geometric
  mean gives each program one equal logarithmic weight. No average IPC
  enters the time calculation. A blank timing field prevents a time
  or speedup estimate. [summary.tex](summary.tex) is generated.
- [scaling.csv](scaling.csv) comes from share.py, with 16,384 checked
  products at one and two harts. [litmus.csv](litmus.csv) gives every
  observed state from litmus.py. Only executable names are shortened
  to Protected, Spatial, Twin, GuardedTwin and ReadPairTwin. The three
  identical Spike reference sets are stored once. Check against the
  published model log with `python3 validate.py --herd PATH/TO/model-results/herd.logs`.
  This is a finite schedule sample.

### Additional timing boundaries

[interfaces.csv](interfaces.csv) gives the maximum setup budget in ps
for input-to-register, register-to-output and input-to-output paths.
These correspond to inputs, outputs and through in the shared script.
Run budgets.py on the grouped capture reports for [Split](paths-split.csv)
and [Guarded](paths-guarded.csv) as well as the earlier variants.
For every machine, compare the register endpoints with r2r.rpt.
If the unrestricted maximum is absent from all groups, include that
report under the name critical.rpt. Flight's new result register is
one such case. The unrestricted timing query determines the period.
The extra file just retains its decomposition. No false path is added.

### Architectural signatures

Use the [historical signature recipe](https://github.com/Ypologist/KryptoNyte/tree/cbaa4b78ea8755d3b45014d5e6630780af0a1cad/tests/sim/summit)
and the [Sail cross-check](https://github.com/Ypologist/KryptoNyte/blob/8792ce02a010073bf01adf176ca914406b6f2f20/tests/sim/summit/EXPERIMENTS.md).
For each public preset, collect the files generated by sweep.py with
wait bounds zero and five. Keep the test subdirectory under each
architecture bucket. Keep the matching Sail output tree as well.
With each upper-case shell variable naming an absolute local results
directory, use the following command.

```sh
python3 signatures.py "$SPIKE_TREE" "$SAIL_TREE" \
  --Protected "$PROTECTED" --W320 "$W320" --Six "$SIX" \
  --Flight "$FLIGHT" --Paired "$PAIRED" --Split "$SPLIT" --Guarded "$GUARDED"
```

[signatures.csv](signatures.csv) separates the two wait schedules.
The script checks each nonempty reference against the actual bytes
returned by Sail and the specified RTL designs. A preset may have
multiple output directories from a resumed run. The collector requires
every expected test and checks any overlapping file in each directory.
The only blank cells are the five windows without the 36-program
PMP-dependent group. Per bucket the corpus digest covers sorted paths,
executable digests and reference signature digests. This is historical
ACT3 coverage. No ACT4 coverage percentage follows from the agreement.

### Platform evidence

Use the [firmware and Linux build](https://github.com/Ypologist/KryptoNyte/tree/f11dd54826c8f5b752a2d4194eaada95875ecf50/tests/sim/summit/linux).
Build a basic initramfs and one with EXTENDED=1. Use the serial
two-hart simulator for Control and Protected and the spatial simulator
for Spatial and GuardedTwin. Supply the respective preset to boot.sh
and save its output directories as Control, Spatial, Protected and
GuardedTwin under one LOGS directory. The [counters and input digests](systems.csv)
identify the actual hardware commits, firmware, kernel, flattened
device tree and RAM filesystem used in each test.

```sh
python3 boots.py "$JUMP" "$IMAGE" "$BASIC" "$EXTENDED_IMAGE" "$LOGS"
```

The collector requires the UART markers in order and records the
total simulator clocks and both retirement counts. Rebuilding firmware
or a filesystem may change timestamps and hashes. Recheck milestones
on a rebuild. Timer interrupts and Linux scheduling can change the
number of instructions. Mixed grants include pre-translation execution
and do not measure translated user-mode throughput. The two workloads
are boot checks without a common timing claim.
