# SummitNyte laboratory

These are proposed KryptoNyte commits. The experiment uses standard RV64GC
encodings, the LP64D ABI and a shared source corpus rebuilt for this target.
Keep the RV32 study separate. NVIDIA's [Olympus optimization guide](https://docs.nvidia.com/olympus-cpu-core-software-optimization-guide-dp12531-001v0-7.pdf)
and [Vera guide](https://docs.nvidia.com/dccpu/vera-perf-tuning-guide/vera-cpu-and-superchip.html)
supply the public resource comparison. Our ROB size, widths, pipeline cuts,
scheduler, predictors, cache model and latency choices are independent.

## Inspect the proposed revisions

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
adds a whole-aperture admission check. Run the scripts from the repository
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
    if [[ $STEM == hierarchy-2 ]]; then opts=(--harts 1 --latency 8); fi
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

Use the [mapped timing recipe](https://github.com/Ypologist/KryptoNyte/tree/8792ce02a010073bf01adf176ca914406b6f2f20/physical_design/summitnyte)
with [the shared flow](https://github.com/Ypologist/KryptoNyte/tree/19f9676a96113524b77ecbbfc297451db99dc6c4/physical_design/asap7).
Select the guard revision of check.sh for guarded. Use the relative
mapping directory from DESIGNS in [evidence.py](evidence.py) under ROOT.
Timing uses Yosys 0.52, ABC and OpenSTA 3.1.0. The ideal 1,000 ps clock,
50 ps input transitions, zero external delays, 2 fF output loads and
ASAP7 RVT TT at 0.70 V and 25 C are shared. R2R includes clock-to-Q,
mapped logic and setup. Report the worst overall path separately.
There are no extracted wires, memory macros, propagated clocks or
physical closure in these estimates.

## Regenerate and check

Run from this directory. Use a scratch copy to collect a new experiment.
The first command needs the local logs and netlists. The remaining
commands need only the checked-in CSV files and standard Python 3.

```sh
python3 evidence.py "$ROOT"
python3 compare.py
python3 validate.py
```

- [runs.csv](runs.csv) records individual runs. For width histograms,
  field k counts clocks with exactly k grants or retirements, starting
  with k equal to zero. A status signal such as issue-queue backpressure
  can coincide with several other signals.
- [mapping.csv](mapping.csv) holds cell count, cell area in square
  micrometres, periods in ps, endpoints and mapped netlist hashes.
  [paths.csv](paths.csv) groups W320 captures. Each row is a different
  maximum and the groups do not form a serial pipeline.
- [times.csv](times.csv) and [summary.csv](summary.csv) use microseconds
  per image and milliseconds per complete suite respectively. The
  aggregate IPC divides total retirements by total cycles. The geometric
  mean gives each program one equal logarithmic weight. No average IPC
  enters the time calculation. A blank timing field prevents a time
  or speedup estimate. [summary.tex](summary.tex) is generated.
- [scaling.csv](scaling.csv) comes from share.py, with 16,384 checked
  products at one and two harts. [litmus.csv](litmus.csv) gives every
  observed state from litmus.py. Only executable names are shortened
  to Protected, Spatial and Twin. Check the observations against the
  published model log with `python3 validate.py --herd PATH/TO/model-results/herd.logs`.
  This is a finite schedule sample.
