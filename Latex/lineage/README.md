# Following a design change across chapters

The editable sources are chapter19.csv and chapter20.csv. A key is stable within its
chapter. The control column names the first comparison or design predecessor.
Additional inputs in combines identify mechanisms brought in from other paths,
including sibling experiments. They are not version-control merge parents.
A blank control starts a new comparison. The section is the part after sec:
in the LaTeX label. The source points into the chapter's data directory.

* [Chapter 19 evidence and regeneration](../CHAPTER19.md). The first RV32I and
  Zmmul entries use the names in [processors.csv](../chapter19/processors.csv).
  The summary calls S3 cycle and D7 drain. Retimed uses 64 names. Credit adds
  four. The individual [product timing trials](../chapter19/products/timing.csv)
  one and lane1, lane2, lane3 are the shared unit and local A, B, C respectively.
  They do not specify pipeline depths. The separate multiply rollout includes
  [all matched configurations and aliases](../chapter19/scalar_zmmul/simulators.csv)
  and the [legacy port checks](../chapter19/scalar_zmmul/legacy.csv).
  For the later RV32 performance and validation intervals check the
  [load](../chapter19/lsu/timer.csv), [port](../chapter19/ports/timer.csv),
  [row](../chapter19/carry64/times.csv), [direction](../chapter19/stride64/times.csv),
  [repair](../chapter19/rejoin64/times.csv), [packed](../chapter19/packed64/times.csv),
  [timing](../chapter19/retime64/times.csv) and
  [supply](../chapter19/supply64/times.csv) comparisons. Each study keeps
  its own probe, ISA, input and timing boundary.
* [Chapter 20 controls and their generator names](../chapter20/README.md).
  Use [Crest](../chapter20/crest/README.md), [Terrace](../chapter20/terrace/README.md)
  and [Confluence](../chapter20/confluence/README.md) for the RV64 timer intervals.
  Relay8 is the generator relay with policies 0 (off), 1 (value), 2 (name) and
  3 (both). RV32 D7 Relay is a separate operand-wakeup experiment.

From Latex, run python3 -B lineage/generate.py then add --check to verify.
The generator checks ordering, comparisons and measured parents against the port
and packed-study manifests. It emits the two TeX tables and whole-images.csv.
That file uses the **ratio of sums**, never the geometric mean of program IPC.
It pairs a control with a variant only for 22 distinct full programs with the
same name, ELF digest and retired instruction count in both. A difference
measures the entire change, which can include more than one mechanism.
The percentage is 100 times the ratio of IPC values minus 100. The period is
the mapped register-to-register estimate in ps. Estimated milliseconds equal
cycles times ps divided by one billion. Missing stage or timing cells are
unreported. See execution.csv in Chapter 19 and runs.csv in Chapter 20 for
program detail. Keep single-iteration and GU100 intervals separate, as well
as results using a different ABI, OS, ISA, number of harts or measurement scope.

## Reading the CoreMark panels

Run `python3 -B lineage/milestones.py --check` and
`python3 -B -m unittest discover -s lineage` from Latex. Omit `--check`
to regenerate the five printed selections and [150 observations](milestones.csv).
The longer [RV32](rv32.tex) and [RV64](summit.tex) catalogs remain available
for following all 208 design keys, including the unprinted forks. The two
chapter CSV files are authoritative for design ancestry.

Each panel has one hart running. Short rows include startup and completion.
GU rows count retired instructions only inside the performance timer.
The standalone and shared RV64 executables have different SHA-256 digests.
Select the performance seed `gzu`, cold caches where applicable, and one
active context. The [paired validation values](../chapter20/guests/steps.tex)
and [RV32 timer files](../chapter19/replay/gu_intervals.csv) retain both seeds.
A slash suffix specifies a run switch on a design. Confluence compares caches
against its own RAM mode and Cairn10 compares Miss against First. A parent
can have no record in the same mode. In that case the difference stays blank.
The percentage in these panels is the change in clocks, so a negative
value is a saving. The two repeat clock sources are
[RV32](../chapter19/replay/clock_pairs.csv) and
[RV64 short](../chapter20/replay/checks.csv). They contain mapped setup
estimates without extracted wires. Clock columns for the long RV64 tests
remain empty. Configuration columns populated from the RV32 summary retain
its stage conventions. Use the hardware tables linked from the panels for
families with different issue, memory, assist and retirement boundaries.

## The closing comparison

From Latex, run `python3 -B lineage/common.py --check` following the two
lineage checks above. Omit the flag to regenerate [the closing rows](../chapter20/final/rows.tex)
and [the six-panel CoreMark index](../chapter21/coremark.tex).
Run `python3 -B -m unittest discover -s lineage` to test the comparisons.

A through E select the existing five image families. C adds the two short
Cairn [whole-guest observations](../chapter20/guests/whole.csv). F uses the
[static and pooled controls](../chapter20/confluence/groups.csv) and the
[paired runs](../chapter20/pooled/pairs.csv). Read the linked image column
for the launcher, and the GU column for the program embedded in it.
Reconstruct each paired span from [both hart intervals](../chapter20/pooled/harts.csv)
as the last finish minus the earliest start plus one. The closing rows
also use the [one-hart runs](../chapter20/intervals/solo.csv). They check both
sets of five guest checksums and the agreement of Harbor and First.
A matched image fixes what ran. It does not isolate changes to the core,
its memory system or its policy unless the experiment controls them.
