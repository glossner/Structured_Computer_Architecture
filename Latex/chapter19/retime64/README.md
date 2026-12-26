# A registered private read on packed DeepNyte

Chapter 19, experiment v1.32.0. [KryptoNyte PR 118](https://github.com/Ypologist/KryptoNyte/pull/118)
merged as [9bf31ad4](https://github.com/Ypologist/KryptoNyte/commit/9bf31ad4eb6bc3d2032db4a9740f17674a7cf1c1).
The remote merge tree equals the reviewed parent
`f2192cc8570889c1cb1d5acdd2ba88124a31d012`. The authoritative Chisel
[implementation](https://github.com/Ypologist/KryptoNyte/blob/9bf31ad4eb6bc3d2032db4a9740f17674a7cf1c1/rtl/DeepNyte/rv32i/src/main/scala/scabook/riscv/PackedDeep.scala)
and [precision tests](https://github.com/Ypologist/KryptoNyte/blob/9bf31ad4eb6bc3d2032db4a9740f17674a7cf1c1/rtl/DeepNyte/rv32i/src/test/scala/scabook/riscv/PackedPrecisionSpec.scala)
are outside the pinned release snapshot.

Start with the [packed
study](../packed64/README.md). Every comparison in this directory
keeps the original ISA, binaries and measurement intervals. The
prior Pivot64 and Span64 receipts are read directly from their
published directories. No timing result has been carried to another
generated circuit by analogy.

## Reading the evidence

* [manifest.csv](manifest.csv) gives the source and gate revisions.
  `pooled` enables ordering by age across lanes. `striped` restricts
  the ordinary candidates to four local winners. The measured interval
  `loadGap` includes the response cut. In all four new trials a successful
  dependent load can issue two clocks after its producer. The 128
  dependent reads here yield 127 such intervals at zero added wait.
* [observed.csv](observed.csv) contains the grant and retirement
  histograms for widths zero through four, including the clipped timer edges.
  The two GU images have distinct hashes and execution histories.
  [times.csv](times.csv) distinguishes timer or kernel clocks from
  whole-harness clocks. Times in ms use the period of the individual
  row, in ps, divided by 1,000,000,000. Speedup is relative to Pivot64
  on the same case. The controller trials and FIR do not constitute
  a CoreMark certification run.
* [integer.csv](integer.csv), [products.csv](products.csv) and
  [fir.csv](fir.csv) include image and retirement digests.
  [schedules.csv](schedules.csv) hashes byte-identical pairs of complete
  compiled FIR execution logs and product grant logs. The pairs are
  Bay/Cove and Arc/Quay. The GU comparison uses full architectural
  streams, costs and counters. No equality of all GU internal signals
  is assumed. A candidate tag on a redirect can affect observed readiness
  without authorizing a grant.
* [memory.csv](memory.csv) and [probes.csv](probes.csv) include denied
  offers, grant spacings and acknowledgements under injected waits.
  [ports.csv](ports.csv) counts the two compiled FIR kernel regions.
  Unproven reads include the lookup boundary where a store leaves.
  ROB-full, no-grant and memory events can overlap.
* [regeneration.csv](regeneration.csv) compares sorted generated
  SystemVerilog manifests against the integrated CPU generator at
  `e338f64e02eef136c3feb4603c69cbedeebff30d`. The intermediate
  `318fda9` named an internal reservation in every preset. Four
  identifiers changed on each earlier build. Scoping that name to
  Quay64 restored byte-for-byte identity on all five.
* [timing.csv](timing.csv) gives setup, clock-to-Q, logic, interface
  periods and cell area. [depth.csv](depth.csv) identifies the timing
  report, peak delay arc and its fanout. [arcs.csv](arcs.csv) starts
  at step zero, the launching Q or QN pin. Every row joins an output
  pin to the next instance and input pin using the mapped Verilog.
  The last sink is a D pin. The count excludes the launching flop.
  [families.csv](families.csv) uses disjoint groups of **capture**
  registers by signal prefix. They are diagnostics, not additive
  pipeline latencies. For example, the store group includes names
  beginning with `payload`, including captured read data. The response
  group includes response metadata. Unclassified and instrumented
  registers remain timed. All flops must be accounted for and the
  unrestricted R2R report must reproduce byte for byte.

## Reproduction

Check the published data from the book root.

```bash
python3 -B RTL/Chisel/scripts/check_kryptonyte_snapshot.py
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

Use Yosys 0.52 (fee39a3284), OpenSTA 3.1.0, Verilator 5.032,
sbt 1.12.9 and Spike 1.1.1-dev for the measurements. The prepared
ASAP7 RVT TT Liberty SHA-256 is
`86f53ce9a8ab73857f4020a5db7dd82694bef2162572c432ecda7c27e22ad0fa`.
The same 1,000 ps trial clock and 2 fF load apply to every map.
No path is excluded from the reported overall limit. No extracted
parasitics, SRAM or external memory delay are implied.

For each trial, follow the [packed commands](../packed64/README.md#reproduce)
with the exact isolated source in `manifest.csv`, substituting
`arc64`, `bay64`, `cove64` or `quay64` for `pool64`. Use this
edition of the timer observer so that companion grants are counted.
Both GU inputs use the [original references](../coremark/references.csv)
and the [unchanged streaming comparison](../lsu/coremark.py). Keep
the original per-image Spike traces and the five native checksums
for each input. The reference parser verifies a 28-byte record
per retirement including execution outside the timer.

Run the supplementary timing analysis for these four maps and
the original Span64 map. Set CH to the book's Latex/chapter19
directory, K to the CPU checkout, R to scratch, and c to the preset.
The input layout is the existing map and sta output, with
`ASAP7_LIB` pointing to the same TT library. Use fresh output
directories for each run.

```bash
T="$CH/retime64"
mkdir -p "$R/analysis" "$R/groups"
python3 -B "$T/trace.py" "$R/mapped/$c" "$R/analysis/$c.csv"
python3 -B "$T/families.py" "$K/physical_design/asap7" "$R/mapped/$c" "$R/groups/$c"
```

For fresh receipts use the checked run structure from
[the packed collector](../packed64/collect.py). Store the measured
revision in `$R/$c.sha`, the tested revision in `$R/checks/$c.sha`,
and the sorted generated hashes in `$R/checks/$c.rtl`. Preserve
the actual exit codes in `checks/gate-$c.rc`, `checks/alu-$c.rc`,
`pilot-$c.rc`, `fixtures-$c.rc`, `probes-$c.rc`, `map-$c.rc` and
`$c-gu.rc`. The pilot requires the multiply and FIR references.
The GU receipt covers both successful comparisons. Build
`checks/preserved.csv` with the same header as regeneration.csv
using [the generator comparison](../packed64/regeneration.py) on
each pair of generated directories. Extract into a new directory.

```bash
PYTHONPATH="$CH" python3 -B "$T/collect.py" "$R" "$R/extracted"
```

The rendering checks recompute timing, path connectivity, grants,
retirements, instruction counts, FIR results and common references.
The earlier trace models are unchanged and are never used as timings.
