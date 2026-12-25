# Where should the multiplier go?

[Chapter 19, v1.24.0](../../04_19_4u_scalar_zmmul.tex) pairs an original RV32I
core with a matching implementation that accepts Zmmul. One control replays
the original software multiply image on both cores. A second comparison
runs the hardware multiply image and estimates the time for the same work
at each implementation's own clock. Keep the short whole-program run,
the 100-iteration timer interval and the legacy diagnostic separate.

The [reviewed KryptoNyte code](https://github.com/Ypologist/KryptoNyte/tree/396e7bffd4a73c31d7cbe457d8abb2e02c589076)
was integrated in [PR 99](https://github.com/Ypologist/KryptoNyte/pull/99)
as [0023171](https://github.com/Ypologist/KryptoNyte/commit/0023171fbbd33b09d96406afdda796a14cf42303).
The source tree is identical at both revisions. The teaching release pin
is unchanged. This directory contains measurements, validation software
and one additional test. Obtain the benchmark sources as described by
the referenced studies. No benchmark binary or raw trace is distributed.

## Check the tables

From the book root using Python 3.11 or newer, run the following.

```sh
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

- [short.csv](short.csv) has 29 triples. Each gives the original simulator
  running RV32I (`base`), the product simulator running RV32I (`soft`)
  and that simulator running the Zmmul build (`hard`). All 25 O1 and four
  O3 base/soft pairs agree on input, retirement digest, instruction count
  and every hart's finishing cycle. Every hart in a row runs the same
  image. `trace` is the checked digest for one hart and `retired` counts
  all harts. Time uses the largest value in `hart_cycles`.
- [comparisons.csv](comparisons.csv) pairs these records with the historical
  [baseline clocks](../timing.csv), the [multi-hart clocks](../throughput/timing.csv)
  and the new [mapped results](mapped.csv). It includes both IPCs, time in
  microseconds for all three combinations, periods in ps, frequencies in
  MHz, mapped area in square micrometres and the ratio of original to new
  elapsed time. [simulators.csv](simulators.csv) records the checkout IDs
  at which the control executables were found and executable digests at
  replay. They identify local builds. Compiler paths and build metadata
  can affect the executable bytes. Check the architectural digests and
  cycle counts when rebuilding.
- [hundred.csv](hundred.csv) matches the GU image, trace, interval bounds
  and instruction mix of both Flow32 runs in [observed.csv](../coremark/observed.csv).
  Use the [long-run reference CRCs](../coremark/references.csv) for these
  two cases. The [one-iteration CRCs](../ilp/coremark.csv) apply only to
  the short pairs. The final performance CRC differs between intervals.
- [legacy.csv](legacy.csv) has a Spike reference count and observed clocks
  for each context running alone. [legacy_mapped.csv](legacy_mapped.csv)
  covers the corresponding simulation tops. The cache and barrel adapters
  have different observable ports from the main comparison.
- [scalar_zmmul_tables.py](../scalar_zmmul_tables.py) checks these joins,
  makespans, GU issue and retirement histograms and signature pairs. Run
  `summary.py` without `--check` to regenerate the comparisons and TeX.

## Hardware and directed tests

Use an isolated checkout at the reviewed revision. Set `K` to its absolute
path, `ZSTUDY` to this directory, `RUN` to a new external work directory
and `SIM=$K/tests/sim`. Export these variables. Use a path without spaces
for `RUN` because the Yosys script takes a single filename token.
Follow the [hardware guide](https://github.com/Ypologist/KryptoNyte/blob/396e7bffd4a73c31d7cbe457d8abb2e02c589076/rtl/SCALAR_ZMMUL.md)
for dependencies. This run used sbt 1.12.9, Verilator 5.032, Spike
1.1.1-dev and bare-metal GCC 14.2.0. The historical generators also used
firtool 1.62.1 and sv2v 0.0.13. Use a disposable source checkout for
legacy generation, which can refresh older tracked build outputs.

| Implementation step | Source or check |
| --- | --- |
| [b8b1b2f](https://github.com/Ypologist/KryptoNyte/commit/b8b1b2f89c13973b40ff4802f0b27603f4dad467) | `Scalar.scala` defines product decode, signed extension and the single and split operators. `RiscvCycle.scala` freezes the product terms with a blocked memory operation. |
| [da83a58](https://github.com/Ypologist/KryptoNyte/commit/da83a581b8c2301f7872823be9bda5519a462e01) | `RiscvSpeculative.scala` selects the product before existing completion and bypass. `RiscvSimul.scala` uses the same four lanes for all harts. The Tag test exercises recovery with live products. |
| [141f407](https://github.com/Ypologist/KryptoNyte/commit/141f407cca7bb4a87794cd27e9dba7dd4edcc862) | Build, compare with Spike, rotate different images across harts and check the 17 hazard words independently. |
| [9bb143e](https://github.com/Ypologist/KryptoNyte/commit/9bb143ec3df6f01bbfcc73f8bedca9b50c972c17) | Cache adapters, barrel context tags, unsupported write suppression and directed cache tests. |
| [c8fd2b8](https://github.com/Ypologist/KryptoNyte/commit/c8fd2b8d5d67d902fa1a04c174dc9bcab6d095fa) | Use the actual DUT ELF on Spike, disable relaxation and add the legacy dot product. |
| [cc54914](https://github.com/Ypologist/KryptoNyte/commit/cc549142847e0a5524aa912a2c788bf5fa29001f) | Include camel-case legacy memory ports in a supplementary report. Rerunning Tetra and Octo STA preserved byte-identical R2R, overall and hold reports. |

The existing [one-step repair](../../04_19_2_RISCV_pipelined.tex) remains in
the source project. Attach [ExistingProductSpec.scala](ExistingProductSpec.scala)
only for the test process. It drives FetchExecute, CachedPipelined with a
256-byte two-way I-cache and raw D port, and all four Barrel4T contexts
with caches bypassed. Both multiply settings run on each pipelined core.
These five checks compare every expected store, including the high words.

```sh
export K ZSTUDY RUN SIM="$K/tests/sim"
mkdir -p "$RUN"
cd "$K"
(cd textbook/rv32i && sbt test)
(cd textbook/rv32i && sbt "set Test / unmanagedSources += file(\"$ZSTUDY/ExistingProductSpec.scala\")" \
  'testOnly *ExistingProductSpec')
(cd rtl/DuoIssueNyte/rv32i && sbt test)
(cd rtl/ReorderNyte/rv32i && sbt test)
(cd rtl/DeepNyte/rv32i && sbt 'testOnly *TagZmmulPrecisionSpec')
bash tests/sim/check_window.sh mulflow
keys="issue1 issuestaged issuecycle issue2 issue3 issue4 reorder specu unified early combined balanced pair32 quad32 quad64 deep retimed tag scout simul1 simul2 simul4 solo1 solo2 solo4"
bash "$ZSTUDY/replay.sh" control $keys
bash "$ZSTUDY/replay.sh" product $keys
```

Start with a single key if desired. The product step reuses Flow32's
44 exact ELFs and adds `mul_hazards.S`. Each hart sees all 45 cases at
waits 0 and 6. The total is 33 hart configurations times 90, or 2,970
checks, exclusive of the original Flow32 gate. This does not certify
every generator setting or cover all possible thread interleavings.

## Short and long replays

Prepare the [short images](../ilp/WEIGHTING.md#rebuild-the-six-coremark-10-images)
using the specified original checkout. Set `IMAGES` to that study's work
directory containing `tag-o1/code.bin` through `mulflow-o3/code.bin`.
The driver checks the manifest SHA-256 values before execution.

```sh
export IMAGES
bash "$ZSTUDY/replay.sh" o1 $keys
bash "$ZSTUDY/replay.sh" o3 issue1 issuecycle issue4 tag
```

Use the [100-iteration procedure](../coremark/README.md) for the original
GU performance and validation inputs. Export `ORIGINAL`, `COREMARK` and
`BASE100`, where `BASE100` is the earlier external work directory containing
`reference`, `gzu` and `gzu-validation`. Preserve both sets of inputs. The
new observer uses the Tag simulator compiled with the multiplier. The
tag, memory and timer definitions are identical to those of the first study.

```sh
export W="$RUN/cm100"
mkdir -p "$W"
ln -s "$BASE100/reference" "$W/reference"
TAG_ZMMUL=1 bash "$ZSTUDY/../coremark/observer.sh" tag
python3 -B "$ZSTUDY/hundred.py" "$BASE100"
python3 -B "$ZSTUDY/hundred.py" "$BASE100" --check
python3 -B "$ZSTUDY/../coremark/latency.py" --tag-zmmul
```

The last command separately runs three dependent chains with 128
operations each. It checks the Spike instruction count and result,
all 128 expected values in RTL and the issue and retirement log.
Minimum grant gaps on Tag+Z are 2, 8 and 2 for an addition, a load
and a low product. Minimum grant to retirement is six for each.
Flow32's corresponding gaps are 4, 8 and 5. On the identical GU
stream the release-at-retirement model in [schedules.csv](../coremark/schedules.csv)
still gives 20,774,805 clocks for the optimistic load chain. At unchanged
GU cycle count Tag+Z would need at most 864.62 ps to tie Flow32.
The measured 0.493 IPC misses both 2 and 2.4. These are short processor
experiments with no reportable benchmark score.

## Legacy evidence and physical estimates

```sh
cd "$K"
for core in zeronyte-zmmul zeronyte-zmmul-cache tetranyte-zmmul octonyte-zmmul; do
  bash tests/run_riscv_conformance_tests.sh --processor "$core" || exit 1
done
python3 -B tests/sim/check_legacy_zmmul.py "$RUN/legacy" zero cache tetra octo
(cd rtl && sbt 'tetraNyteZmmul/testOnly *CacheZmmulSpec' 'octoNyteZmmul/testOnly *CacheZmmulSpec')
```

The earlier independently linked reference could stall on a compressed
padding word. Use the same ELF on both engines, disable relaxation
and restrict Spike to RV32I plus Zmmul. Each adapter passes 44 signatures.
The dot program checks every prefix of 16 signed products. Both versions
store 535 last. One uses software arithmetic, the other executes 16
hardware MULs. These older interfaces provide no full retirement trace.
The two barrel cache wrappers have separate Scala tests. Their adapters
do not establish general interrupt or illegal-instruction semantics.

Prepare `ASAP7_LIB` as in the [ASAP7 scripts](https://github.com/Ypologist/KryptoNyte/tree/396e7bffd4a73c31d7cbe457d8abb2e02c589076/physical_design/asap7).
Map emitted RTL with Yosys 0.52 and ABC, then run OpenSTA 3.1 using
ASAP7 RVT TT, 0.70 V, 25 C, an ideal 1 ns reference clock, zero I/O
delay, 50 ps input transitions and 2 fF output loads. Time equals
measured cycles times the mapped register-to-register period. Report
the all-path limit separately. These are pre-layout estimates. The older
generators' ordinary hierarchical Verilog goes into a temporary input
directory with the suffix expected by the mapper. Use the original
hierarchical output before any technology transformation.

```sh
export ASAP7_LIB
bash "$ZSTUDY/replay.sh" map $keys zero cache tetra octo
python3 -B "$ZSTUDY/collect.py" "$K" "$RUN" "$RUN/tables"
for f in mapped short hundred legacy legacy_mapped; do
  cmp "$ZSTUDY/$f.csv" "$RUN/tables/$f.csv" || exit 1
done
```

The collector rechecks the netlist digest, mapped inventory, path
classes, all single-hart trace files, SMT statistics, legacy logs and
signatures, and both long-run image and trace digests. The checked-in
`rtl_manifest` is the SHA-256 of the mapper's `rtl.sha256` file.
Keep diffs from different tool versions separate from these records.
