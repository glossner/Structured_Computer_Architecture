# Window capacity and useful throughput

Use the [Chapter 19 experiment record](../../../CHAPTER19.md) for
compiler versions, flags, inputs and the separate timing boundaries.
All four targets share four issue banks, four four-stage multipliers,
the same bypass and prediction rules, ordered retirement and one
head-ordered data service. Doubling the rows changes the ROB, issue
and memory-order arrays together. The physical file retains its 16
extra names. The two sizes use 80 and 112 names, both with seven-bit tags.

| Reproducible revision | Setting | Change |
|---|---|---|
| [Flow](https://github.com/Ypologist/KryptoNyte/tree/deeb75f61ec8db505ceea753d5824cdb5fef6896) | `mulflow` | Eight rows, four product lanes |
| [Pair](https://github.com/Ypologist/KryptoNyte/tree/1676f2068d4efa0cde1cefa984ec77d9230ff1fb) | `muladd` | Same size, optional adjacent MUL and ADD |
| [Flow64](https://github.com/Ypologist/KryptoNyte/commit/ddcd9fa7aa092284dadc3e30db64a954a96c0886) | `flow64` | Sixteen rows with independent issue |
| [Pair64](https://github.com/Ypologist/KryptoNyte/commit/41aa1b41b73e3e88a51073b085c0956ce1e4f139) | `pair64` | Same sixteen rows with pairing enabled |

Use the [combined proposal](https://github.com/Ypologist/KryptoNyte/tree/a2b1f92e99fbb49eced3ad92e5805230c286718c)
to run all four settings. These revisions are under review. They
do not replace the book's scalar release pin. The
[engineering record](https://github.com/Ypologist/KryptoNyte/blob/a2b1f92e99fbb49eced3ad92e5805230c286718c/physical_design/asap7/MULFLOW64.md)
links the Chisel generator, scheduler and blocked-load wrap test.
Each larger variant passed 4 Chisel tests, 44 Spike comparisons,
44 repeats with memory waits and four directed programs under
both response settings. Both simulators also checked each of the
45 existing binary images for identical ordered retirements.

## Read the evidence

* [profiles.csv](profiles.csv) and [histograms.csv](histograms.csv)
  contain 32 simulations, each observed during the whole program and
  during kernel retirement. The observer uses a second driver over
  the same Verilator archive. It checks the instruction stream,
  retirement cycles and counters against the ordinary simulation.
  Every event has a sparse histogram. Missing bins have zero clocks.
  `occupancy` counts rows, `pending`, `awake` and `eligible` count
  instructions, `free` counts physical names. `rob_block` is one Boolean
  sample per clock. `joined` and `linked` count paired grants and
  retirements. Widths count architectural positions.
* [cadence.csv](../flow/cadence.csv) restricts the assembly grant
  counts to the kernel PCs and retains their own first and last edges.
  [filter.csv](../flow/filter.csv) counts memory and control events in
  the compiled filter. [kernels.csv](kernels.csv) uses the retirement
  interval throughout. Compare 1024 outputs in each filter. The hand
  schedules measure register arithmetic, while the compiled filters
  include data movement. The binary-only DSP archive is separate.
* [Timing](../flow/timing.csv) includes port counts, report endpoints,
  netlist and RTL digests. [Stage budgets](../flow/stages.csv) cover
  disjoint groups of flops. [select.csv](select.csv) probes just the
  final product multiplexer. Use the worst whole-core register path for
  primary time and the worst path including ports for sensitivity.
  Both estimates are pre-layout at ASAP7 RVT TT, 0.70 V, 25 C, 2 fF.
* [activity.csv](activity.csv) adds counters for each set of 21 programs.
  Grants include work in flight at the stop and work discarded on
  correction. One linked computation still consumes two issue positions.
  [comparisons.csv](comparisons.csv) varies one setting at a time.
  Time ratios divide the candidate by its control. Wins count individual
  programs with shorter estimated execution time. Parity in ps equals
  control time in ps divided by candidate clocks. [suite.csv](../suite.csv)
  contains the per-program absolute times and hashes. For each image
  the same-ISA designs must agree on the instruction stream.
* The [simulation receipts](../flow/time.csv) contain the five retirement
  bins for all complete programs. The eight focused traces per design
  additionally have distributions for issue, occupancy and readiness.
  Several counters can increment together. Do not sum them as lost time.

## Reproduce and check

Follow the [KryptoNyte lab](https://github.com/Ypologist/KryptoNyte/blob/a2b1f92e99fbb49eced3ad92e5805230c286718c/tests/sim/issue_study/d7mul/README.md#compare-eight-and-sixteen-resident-rows)
including its earlier controls. Keep the absolute directory variables.
Run these commands from the book root. Verification compares the
32-entry receipts independently before checking the combined study.

```bash
D=Latex/chapter19
python3 -B "$D/products/verify.py" "$OUT" "$trialroot" "$F" "$P" --window "$W"
python3 -B "$D/summary.py" --check
python3 -B -m unittest discover -s "$D"
python3 -B RTL/Chisel/scripts/check_kryptonyte_snapshot.py
```

For a new measured revision, the following import writes data files
in the book checkout. It checks that the earlier controls have not
changed. Follow the cumulative collection instructions in CHAPTER19.md
for any new timing or RTL digests before regenerating the tables.

```bash
python3 -B "$D/products/window/collect.py" "$W/comparison" "$F64" "$P64" \
  "$W/cadence" "$W/probe" "$W/selection"
python3 -B "$D/summary.py"
```
