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
python3 -B -m unittest test_replay_tables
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
