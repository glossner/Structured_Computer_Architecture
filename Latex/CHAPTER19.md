# Chapter 19 experiment record v1.28.0

[The matched toolchain replay](chapter19/replay/README.md) keeps the
original tables intact. Its two-by-two mapping experiment shows why
the fastest issue width can change even when every instruction and
cycle count agrees. Compare both timing boundaries for each image.

[Where did the four-wide filter go?](04_19_4y_carry.tex) combines
the 64-entry Flow64 window with Pfinish. It follows one grant
bubble through four implementations. Pulse64 retires 7,168
interleaved instructions in 1,861 clocks and finishes the compiled
filter calls in an estimated 6.937 and 6.721 microseconds. Flow64
still wins elapsed time on the register-only schedule. The later
100-iteration CoreMark check holds Pulse64 fixed. See the
[engineering record and data](chapter19/carry64/README.md) and
[separate cumulative panel](04_19_5_cumulative.tex).
The original comparisons and teaching release pin are unchanged.

## v1.27.0

[Can we keep the gains from both pipelines?](04_19_4x_ports.tex)
recombines return prediction and forwarding with the corrected
Paced memory path and four product lanes. It measures a one-clock
integer dependence, an eight-entry store queue, a second independent
read path and two changes to the stage boundaries.
The [data guide](chapter19/ports/README.md) identifies exact commits,
counter scopes and matched ASAP7 estimates. The new
[cumulative panel](04_19_5_cumulative.tex) keeps the earlier inputs,
tables, release pin and final RV32I comparison intact.

## v1.26.0

[One port, two ways to finish a load](04_19_4w_lsu.tex) keeps
Flow32 as the Zmmul control. It compares early read completion,
single-store disambiguation and a rotating issue reservation.
The [reproduction guide](chapter19/lsu/README.md) links the exact
revisions, the lost-read-fault regression, hardware traces and
mapped timing boundary. GU performance and validation stay
separate from the 22-program O1 and O3 cohorts. The
[cumulative comparison](04_19_5_cumulative.tex) keeps the
original RV32I images last and preserves the teaching pin.

## v1.25.0

[When does hardware floating point save time?](04_19_4v_floating.tex)
pairs the five Embench programs that execute FP helpers at O1 and O3.
The [helper census, revisions and replay guide](chapter19/deepfp/README.md)
separate the integer CoreMark intervals and the SOR kernel. The
[cumulative comparison](04_19_5_cumulative.tex) retains the full
22-image RV32I table at the end. The teaching pin is unchanged.

## v1.24.0

[Where should the multiplier go?](04_19_4u_scalar_zmmul.tex)
pairs 25 RV32I implementations with their Zmmul settings, reports
four O3 controls, two 100-iteration Tag runs and a separate dot
diagnostic for older ports. See the [measurements and replay guide](chapter19/scalar_zmmul/README.md)
and [reviewed hardware](https://github.com/Ypologist/KryptoNyte/tree/396e7bffd4a73c31d7cbe457d8abb2e02c589076).
The new cumulative table uses one copy per active hart and keeps
the original 22-image comparison last. The teaching pin is unchanged.

## Version 1.23.0

[Can DeepNyte reach 2.4 IPC on CoreMark?](04_19_4t_coremark.tex)
compares seven 100-iteration builds on Tag and Flow32 plus a matched
Scout run. The [replay guide](chapter19/coremark/README.md) gives the
source revision, flags, CRC and retirement checks, model assumptions,
and instructions for regenerating every table. This is a separate
processor experiment. It leaves the previous compiler trials, the
cumulative comparison and the released teaching snapshot intact.

## Version 1.22.0

[Whose IPC is the average?](04_19_4s_weighting.tex) follows the
block-supply experiments. It separates the original 22 images, 21
common programs and 19 Embench programs. The [replay guide](chapter19/ilp/WEIGHTING.md)
covers the two sets of block scans, six CRC-checked CoreMark runs
and four published IPC examples. The software experiment uses
[KryptoNyte 7ba05d8](https://github.com/Ypologist/KryptoNyte/tree/7ba05d870f50da8f67d5b51426970c86813d23da).
It leaves the processor comparison, original O1 images and teaching pin intact.

## Version 1.20.0

[Can the next block arrive in time?](04_19_4r_blocks.tex) compares Tag,
Tandem, Scout and Coupled. The [replay guide](chapter19/blocks/README.md)
links to the proposed hardware at [ecf2cf4](https://github.com/Ypologist/KryptoNyte/tree/ecf2cf4ac25a03a8be4b8de58c9857e595c4dcaf).
It separates the measured four-bank designs from the idealized
[replay experiments](chapter19/taxonomy/README.md) and compares
Flow32 on the 21 common algorithms in its own ISA cohort. The last
comparison now covers 53 RV32I mappings, 15 Zmmul mappings including
the historical timeout, and two unmeasured configurations. The
teaching release pin is unchanged.

## Version 1.19.0

[Physical names in flight](04_19_4o_cadence.tex) keeps the eight-row
Retimed window fixed and varies physical capacity from 64 to 76.
The [replay guide](chapter19/names/README.md) traces the clock-11 gap,
separates free-list pressure from blocked dispatch, and pairs every
image with its own elapsed-time estimate. The final comparison now has
50 RV32I and 15 Zmmul maps, including the original timeout, plus two
unmeasured configurations. The proposed hardware leaves the pinned
teaching release unchanged.

## Version 1.18.0

[Instruction window capacity](04_19_4q_window.tex) compares eight
and sixteen rows, first without pairing and then with the same optional
MUL and ADD rule. The [window lab](chapter19/products/window/README.md)
includes exact implementation revisions, occupancy and grant distributions,
matched times and reproducible checks. Short questions and answers
now follow the measured examples throughout the chapter.
The cumulative comparison includes 48 RV32I and 15 Zmmul mappings,
including the historical timeout, and two unmeasured configurations.
The compiler comparison keeps the archived DSP image separate.

## Version 1.17.0

[A bottleneck taxonomy for a wide processor](04_19_4p_bottlenecks.tex)
connects the retirement experiment, branch studies, calibrated replay
and wakeup comparisons. The [reproduction guide](chapter19/taxonomy/README.md)
defines units and overlapping counters, compares two- and four-wide
recovery and gives a clock budget against each control. Alternative
direction predictors and joint schedules are replay experiments only.
The cumulative hardware profiles and release pin are unchanged.

[Where did the next issue group go?](04_19_4o_cadence.tex) follows
the grants and retirements on the original cores and on four new
settings. The [lab and reproducibility guide](chapter19/throughput/README.md)
includes exact proposed source revisions, active-count sweeps,
the one-hart cohorts, per-job timings, shared batches and mapped
path budgets. These experimental revisions do not change the scalar
release pin.

This revision records the RV32I measurements behind the cache, issue-width
and scheduling sections. The [call experiment](#replay-the-d7-call-experiment)
tests two implementation choices on unchanged executables. The
[indexed-load experiment](#replay-the-d7-indexed-load-experiment)
then chooses a dependent data pair using the original D7 traces.
The [SMT experiment](#replay-simulnyte) adds a
separate concurrent comparison. It leaves the teaching snapshot unchanged.
The [final comparison](#reproduce-and-extend-the-final-processor-tables)
combines measured cycles with mapped ASAP7 TT register-to-register
setup periods. The [path data](chapter19/timing.csv) also identify
the worst paths including I/O. [Paired comparisons](chapter19/comparisons.csv)
give each change relative to its own baseline. The [precise exception
examples](#replay-the-precise-exception-examples) add a cycle-by-cycle
check of which instructions actually retire.

The [D7 compiler and ILP study](chapter19/ilp/README.md) compares
the original 22 traces with idealized schedules and measured retirement
gaps. It then pairs the 21 source-backed builds at O1, O3 and an
experimental unrolling setting. The [per-program data](chapter19/ilp/programs.csv)
and [cohort summaries](chapter19/ilp/totals.csv) stay separate from
the fixed-image hardware comparison. The [retirement experiment](#replay-the-d7-retirement-experiment)
tests how much of the gap two new hardware options can recover on
these same binaries. The [target study](#replay-the-d7-target-and-recovery-experiments)
then changes indirect prediction and early fetch separately.
The [D7 accounting and product study](#replay-the-d7-accounting-and-product-experiments)
compares speculative repairs, controlled timing models, hardware
multiply and optional pairing on separately identified cohorts.

## Sources

| Experiment | KryptoNyte revision | Status at this revision |
|---|---|---|
| Scalar listings and Gshare | [3aca3dba971572c258c23e713932f518796d2468](https://github.com/Ypologist/KryptoNyte/tree/3aca3dba971572c258c23e713932f518796d2468/textbook/rv32i) | Pinned `textbook-rv32i-v1.0.0` |
| Original two-slot core | [a56b76e20887a9803390ea3cddc3fa820b0a95a7](https://github.com/Ypologist/KryptoNyte/tree/a56b76e20887a9803390ea3cddc3fa820b0a95a7/rtl/DuoIssueNyte/rv32i) | Released `duoissuenyte-rv32i-v1.0.0` |
| Four in-order widths and cache replay | [f744d26efe45b7bc8c0bc763674a387890eea704](https://github.com/Ypologist/KryptoNyte/tree/f744d26efe45b7bc8c0bc763674a387890eea704) | Pending [PR #56](https://github.com/Ypologist/KryptoNyte/pull/56) |
| ReorderNyte and combined repeat | [4899a920d0303e5a6ae09b2787bf0e43403c1b37](https://github.com/Ypologist/KryptoNyte/tree/4899a920d0303e5a6ae09b2787bf0e43403c1b37) | Pending [PR #57](https://github.com/Ypologist/KryptoNyte/pull/57), based on #56 |
| SpecuNyte | [9c51016e4d010c0374fcd05278c86ec09d9d7b3a](https://github.com/Ypologist/KryptoNyte/tree/9c51016e4d010c0374fcd05278c86ec09d9d7b3a) | Pending [PR #58](https://github.com/Ypologist/KryptoNyte/pull/58), based on #57 |
| Two-wide control and both QuadReorderNyte configurations | [03392562b76e91dd9e7a100db808c515cab01f3b](https://github.com/Ypologist/KryptoNyte/tree/03392562b76e91dd9e7a100db808c515cab01f3b) | Pending [PR #59](https://github.com/Ypologist/KryptoNyte/pull/59), based on #58 |
| DeepNyte and matched mapping scripts | [cdb023a582c52edf470fd624a53d2b08c81e7dce](https://github.com/Ypologist/KryptoNyte/tree/cdb023a582c52edf470fd624a53d2b08c81e7dce) | Pending [PR #60](https://github.com/Ypologist/KryptoNyte/pull/60), based on #59 |
| SpecuNyte issue and recovery controls | [b8abb23f9449ae780e3b95c0ab52769bee63eb6f](https://github.com/Ypologist/KryptoNyte/tree/b8abb23f9449ae780e3b95c0ab52769bee63eb6f) | Pending [PR #61](https://github.com/Ypologist/KryptoNyte/pull/61), based on #60 |
| ASAP7 mapping and physical design | [b3c8ce52e2dae4f7b61600a40ae6a12a5e11b073](https://github.com/Ypologist/KryptoNyte/tree/b3c8ce52e2dae4f7b61600a40ae6a12a5e11b073/physical_design/asap7) | Pending [PR #62](https://github.com/Ypologist/KryptoNyte/pull/62), based on #61 |
| Balanced recovery, tests and ASAP7 reporting | [0d9c8ed47efcd3dd569a5c15def31fdcacfe028f](https://github.com/Ypologist/KryptoNyte/tree/0d9c8ed47efcd3dd569a5c15def31fdcacfe028f) | Pending [PR #63](https://github.com/Ypologist/KryptoNyte/pull/63), based on #62 |
| One-step multiply repair | [8d1e55fa3cf297c4468c3dbc4a451aca1eb6d49b](https://github.com/Ypologist/KryptoNyte/tree/8d1e55fa3cf297c4468c3dbc4a451aca1eb6d49b/textbook/rv32i) | Pending [PR #64](https://github.com/Ypologist/KryptoNyte/pull/64), independent of #63 |
| Retimed DeepNyte | [316de8dc7f69a0551566723750716d18170667b4](https://github.com/Ypologist/KryptoNyte/tree/316de8dc7f69a0551566723750716d18170667b4) | Pending [PR #65](https://github.com/Ypologist/KryptoNyte/pull/65), based on #63 |
| Staged scalar | [e6542a7dfaba0f5498972655e71dca83a0503f52](https://github.com/Ypologist/KryptoNyte/tree/e6542a7dfaba0f5498972655e71dca83a0503f52) | Pending [PR #66](https://github.com/Ypologist/KryptoNyte/pull/66), based on #65 |
| Scalar trials through S3 | [c36d2608a6cdc7d20af6009355d47234ccfa4959](https://github.com/Ypologist/KryptoNyte/tree/c36d2608a6cdc7d20af6009355d47234ccfa4959) | Pending [PR #67](https://github.com/Ypologist/KryptoNyte/pull/67), based on #66 |
| DeepNyte through D7 | [c061ff3cc19930b46436ae3a0be64a81de33fd58](https://github.com/Ypologist/KryptoNyte/tree/c061ff3cc19930b46436ae3a0be64a81de33fd58) | Pending [PR #68](https://github.com/Ypologist/KryptoNyte/pull/68), based on #67 |
| All trial fingerprints and reports | [cf96c53c486a8f6eac3fd42c0d21c43dc986346a](https://github.com/Ypologist/KryptoNyte/tree/cf96c53c486a8f6eac3fd42c0d21c43dc986346a) | Reporting revision of #68 |
| SimulNyte and reference tests | [ac8ed3cf21798bf77bdd26d6871f969902bec94a](https://github.com/Ypologist/KryptoNyte/tree/ac8ed3cf21798bf77bdd26d6871f969902bec94a) | Pending [PR #69](https://github.com/Ypologist/KryptoNyte/pull/69), based on #68 |
| SimulNyte measurements | [d24730626f61327635bdbbe1ccb16a15d9a96756](https://github.com/Ypologist/KryptoNyte/tree/d24730626f61327635bdbbe1ccb16a15d9a96756) | Pending [PR #70](https://github.com/Ypologist/KryptoNyte/pull/70), based on #69 |
| D7 control-transfer fusion, F1 and F2 | [b4cf8f09a1acbdfcf9b0a52f549e44e23a4b69ed](https://github.com/Ypologist/KryptoNyte/tree/b4cf8f09a1acbdfcf9b0a52f549e44e23a4b69ed) | Pending [PR #71](https://github.com/Ypologist/KryptoNyte/pull/71), based on #68 |
| D7 indexed-load fusion | [a370ba8563f48f5fc7e0ff58330d4e63d11dd81c](https://github.com/Ypologist/KryptoNyte/tree/a370ba8563f48f5fc7e0ff58330d4e63d11dd81c) | Pending [PR #72](https://github.com/Ypologist/KryptoNyte/pull/72), based on #71 |
| D7 retirement, Stream and Sustained | [26d9f79c87e7ebcb40d4be4e0e485c8dde175a47](https://github.com/Ypologist/KryptoNyte/tree/26d9f79c87e7ebcb40d4be4e0e485c8dde175a47) | Pending [PR #73](https://github.com/Ypologist/KryptoNyte/pull/73), based on #72 |
| D7 BTB-D and BTB-F | [8d05b441018af9206e405675f831643fa9243faf](https://github.com/Ypologist/KryptoNyte/tree/8d05b441018af9206e405675f831643fa9243faf) | Pending [PR #74](https://github.com/Ypologist/KryptoNyte/pull/74), based on #73 |
| D7 both and RAS | [82d8656fe41a6ea7a436fa23f0b051c203abd60e](https://github.com/Ypologist/KryptoNyte/tree/82d8656fe41a6ea7a436fa23f0b051c203abd60e) | Pending [PR #75](https://github.com/Ypologist/KryptoNyte/pull/75), based on #74 |
| D7 ahead | [75cb9a87beab48ce8309e9cbb7d120c7a2235840](https://github.com/Ypologist/KryptoNyte/tree/75cb9a87beab48ce8309e9cbb7d120c7a2235840) | Pending [PR #76](https://github.com/Ypologist/KryptoNyte/pull/76), based on #75 |
| D7 conditional checkpoint | [7bb062f6403e5c6144a85a06e1d3e473c0550820](https://github.com/Ypologist/KryptoNyte/tree/7bb062f6403e5c6144a85a06e1d3e473c0550820) | Pending [PR #77](https://github.com/Ypologist/KryptoNyte/pull/77), based on #76 |
| D7 prefix masks | [a564edfeb4b39f8b5c92b2d8781180717d237805](https://github.com/Ypologist/KryptoNyte/tree/a564edfeb4b39f8b5c92b2d8781180717d237805) | Pending [PR #79](https://github.com/Ypologist/KryptoNyte/pull/79), based on #77 |
| D7 shared Zmmul | [0e41e263f96332c09a7616fe18cadf9d76f53c4f](https://github.com/Ypologist/KryptoNyte/tree/0e41e263f96332c09a7616fe18cadf9d76f53c4f) | Pending [PR #78](https://github.com/Ypologist/KryptoNyte/pull/78), based on #68 |
| D7 local products, A through C | [dad79a2cf40d6016fb231e53b50076b73aedca2d](https://github.com/Ypologist/KryptoNyte/tree/dad79a2cf40d6016fb231e53b50076b73aedca2d) | Pending [PR #80](https://github.com/Ypologist/KryptoNyte/pull/80), based on #78 |
| D7 Flow | [deeb75f61ec8db505ceea753d5824cdb5fef6896](https://github.com/Ypologist/KryptoNyte/tree/deeb75f61ec8db505ceea753d5824cdb5fef6896) | Pending [PR #81](https://github.com/Ypologist/KryptoNyte/pull/81), based on #80 |
| D7 Pair | [1676f2068d4efa0cde1cefa984ec77d9230ff1fb](https://github.com/Ypologist/KryptoNyte/tree/1676f2068d4efa0cde1cefa984ec77d9230ff1fb) | Pending [PR #82](https://github.com/Ypologist/KryptoNyte/pull/82), based on #81 |
| D7 Flow64 and Pair64 | [a2b1f92e99fbb49eced3ad92e5805230c286718c](https://github.com/Ypologist/KryptoNyte/tree/a2b1f92e99fbb49eced3ad92e5805230c286718c) | Pending [PR #86](https://github.com/Ypologist/KryptoNyte/pull/86), based on #82 |
| Retimed 72 and 76 | [04ac5a1365b01c0c2444951bec416ad4b3d5e75f](https://github.com/Ypologist/KryptoNyte/tree/04ac5a1365b01c0c2444951bec416ad4b3d5e75f) | Pending [PR #87](https://github.com/Ypologist/KryptoNyte/pull/87), based on #85 |

Use the #57 revision for the **original five designs**. The original two-slot
release predates the common benchmark memory option. The pending commits
are reproducibility references. They are separate from the version
selected by [the book's lock file](../RTL/Chisel/kryptonyte-rv32i.lock.json).
A later snapshot update requires review of an exact release.

## Check the scalar baseline

From the book repository root, with the Chisel build prerequisites installed,
run the existing snapshot check and the three RV32I benchmark cases.

```sh
python3 RTL/Chisel/scripts/check_kryptonyte_snapshot.py
export BOOK="$PWD/RTL/Chisel"
(cd "$BOOK" && sbt 'testOnly scabook.riscv.RiscvBenchmarkSpec -- -z "pure RV32I" -z Dhrystone -z CoreMark')
```

These are the reproduced cycle counts from
[`RiscvBenchmarkSpec.scala`](../RTL/Chisel/src/test/scala/scabook/riscv/RiscvBenchmarkSpec.scala).
The three images are in [the benchmark resources](../RTL/Chisel/src/test/resources/benchmark).
The testbench's time estimates and the carry-select examples in the book
use different clock assumptions. Compare the cycles first.

| Image | Single cycle | No forwarding | Bypass | BTFN | Gshare | Result |
|---|---:|---:|---:|---:|---:|---:|
| Dhrystone 2.1, 20 runs | 13,826 | 24,311 | 19,958 | 15,878 | 15,806 | 1 |
| EEMBC CoreMark 1.0, one iteration | 874,891 | 1,643,060 | 1,160,199 | 981,463 | 957,453 | 1 |
| FIR and dot product together | 6,511 | 12,575 | 8,774 | 6,942 | 6,828 | 1,809 |

The Dhrystone and CoreMark flat images matched both the archived
`-O1` binaries and fresh builds byte for byte. The 356-byte combined DSP
image was checked by SHA-256. Its source build was unavailable. The
hardware Zmmul image is a separate experiment. All multiplication in
the comparison below runs in software.

## Reproduce the combined run

Use a separate checkout at the #57 KryptoNyte commit above.
Follow the [RV32I test prerequisites](https://github.com/Ypologist/KryptoNyte/blob/4899a920d0303e5a6ae09b2787bf0e43403c1b37/rtl/DuoIssueNyte/rv32i/README.md)
and the [study build instructions](https://github.com/Ypologist/KryptoNyte/blob/4899a920d0303e5a6ae09b2787bf0e43403c1b37/rtl/DuoIssueNyte/rv32i/STUDY.md).
Keep `BOOK` from the previous step and set the following absolute paths.

| Variable | Required input |
|---|---|
| `ORIGINAL` | Original benchmark archive with `bench.ld`, `binaries`, `coremark` and `dhrystone`. Source rebuilds require this external archive. |
| `EMBENCH` | Clean [Embench-IoT 1.0 tree at 0466a18e4f6b47e19598d7c6ba72916d54b68f65](https://github.com/embench/embench-iot/tree/0466a18e4f6b47e19598d7c6ba72916d54b68f65) |
| `PICOLIBC` | Picolibc 1.8.10 with headers and `lib/rv32i/ilp32` |

The [build script](https://github.com/Ypologist/KryptoNyte/blob/4899a920d0303e5a6ae09b2787bf0e43403c1b37/tests/sim/issue_study/build.py)
checks Clang, LLD and llvm-objcopy 21.1.8. Use the RV32I libgcc from
GCC 14.2.0. The common build flags are

```text
--target=riscv32 -march=rv32i -mabi=ilp32 -ffreestanding -fno-builtin
-nostdlib -fuse-ld=lld -Wno-macro-redefined -T bench.ld -O1
```

Embench uses the 19 programs' own validation and repeat counts with
`CPU_MHZ=1` and `WARMUP_HEAT=1`. This is a fresh build. The historical
archive has no corresponding Embench inputs. No benchmark sources are
included with this revision.

Run from the KryptoNyte root with its toolchain on `PATH`.

```sh
tests/sim/check_issue.sh
tests/sim/check_reorder.sh
python3 tests/sim/issue_study/build.py
python3 tests/sim/issue_study/measure.py
python3 tests/sim/issue_study/reorder.py
python3 tests/sim/issue_study/gshare.py
```

* The architectural gate uses strict alignment, Verilator 5.032, the
  old-framework architectural suite at `9bceaf5c`, RISCOF 1.25.3,
  plugins at `940f5de6` and Spike at `7b0bced8`. It compares signatures
  and retirements for 38 integer cases, `fence-01` and
  `misalign1-jalr-01` on each design. ReorderNyte also ran all 40 with
  delayed responses. The [ReorderNyte instructions](https://github.com/Ypologist/KryptoNyte/blob/4899a920d0303e5a6ae09b2787bf0e43403c1b37/rtl/ReorderNyte/rv32i/README.md)
  identify the two trace files for the worked example.
* The benchmark gate uses `spike --isa=rv32i_zicclsm` to model the
  scratchpad's unaligned transfers. It excludes the Spike boot ROM.
  Every DUT uses the same 4 MiB direct memory, one data transfer per
  cycle and the first nonzero result store as the stopping condition.
  The mailbox is at `0x80001000` for the DSP image and `0x80040000`
  otherwise. Across five designs and 22 images, all 110 runs matched
  Spike counts and results. The complete RTL retirement stream digests
  agreed across designs for each image. Repeating all 110 runs reproduced
  the counters and digests. No official scores or certification follow.
* In the ignored `tests/sim/build/study` directory, `measurements.json`
  and `reorder.json` give cycle and retirement counts.
  For each design take the geometric mean of the 22 ratios
  `retired / cycles`. Do not divide the totals to reproduce that mean.
  The combined FIR and dot product is one image. Use the matched
  ASAP7 flow below for the scalar, width and scheduling comparisons.

## Reproduce the speculative window experiments

The three proposed changes share the same integer decoder, ALU, memory
adapter and stored inputs as the original run. Use the #60 commit for
the combined harness. To reproduce the exact original RTL build of a
configuration, generate `specu` at #58, `pair32`, `quad32` and `quad64`
at #59 and `deep` at #60. Retain these generated files for ASAP7. The scalar book lock stays at its existing release.

Run from the KryptoNyte root after the original manifest and baseline
streams have been generated. Preserve the ignored study directory when
switching revisions in a dedicated experimental checkout.

```sh
for name in specu pair32 quad32 quad64 deep
do
  tests/sim/check_window.sh "$name"
  python3 tests/sim/issue_study/window.py "$name"
done
```

Each gate runs Verilator lint and checks the same 40 RV32I ELFs against
Spike, first with immediate response and again with a delay starting
at six cycles and then cycling from one through six and zero. Four more
ELFs run at both latencies. The worked trace comes from
`rtl/QuadReorderNyte/rv32i/target/quad32/speculation.6.exec` and
`rtl/DeepNyte/rv32i/target/speculation.6.exec`. Prefix recovery, concurrent
wakeup, name reuse, alignment, errored transfers and wrong-path stores
also have directed Chisel tests. These are environment-specific checks.

The benchmark runner uses immediate, byte-addressable scratchpad memory.
It checks the input hash, result and retirement count for each image.
The SHA-256 covers all seven 32-bit words per retirement in order on
the little-endian host. The fields are PC, instruction, destination,
write value, memory address, store mask and store data. A forwarded
load still contributes its effective address. The reference stream is
the one-wide RTL run validated against Spike counts and results.

For each image divide retired instructions by measured cycles. Give each
image equal weight when taking the geometric mean. For event fractions
sum the raw counters across images **before** dividing by total cycles.
A redirect includes an indirect jump predicted sequentially. Subtract
one from the cycle difference between a redirect and the next retirement
to count empty cycles. The predictor trains only from committed branches.

## Reproduce the two-wide issue and recovery controls

Use the preserved `specu` result from #58.
Use the [tested source at 74a3aaccd4db9da61ab30cc6514da0b3c00b136e](https://github.com/Ypologist/KryptoNyte/tree/74a3aaccd4db9da61ab30cc6514da0b3c00b136e)
for the three new settings. The [#61 experiment notes](https://github.com/Ypologist/KryptoNyte/blob/b8abb23f9449ae780e3b95c0ab52769bee63eb6f/rtl/SpecuNyte/rv32i/CONTROLS.md)
were the only subsequent change, alongside a link in the core README.
These are proposed commits. The book's release lock remains unchanged.

Keep the benchmark inputs, reference streams and `BOOK` from
the preceding experiments. Run from the KryptoNyte repository root.

```sh
set -eu
for name in unified early combined
do
  tests/sim/check_window.sh "$name"
  JOBS=4 python3 tests/sim/issue_study/window.py "$name"
done
```

All three settings retain two issue ports, eight two-slot ROB rows, 48
physical registers, the 64-entry predictor and the ordered data port.
`unified` changes selection, `early` changes redirect timing, and
`combined` changes both. Each build passed the architectural tests twice
and the four earlier directed ELFs plus `control` with both responses.
The trace for the figure is in
`rtl/SpecuNyte/rv32i/target/<name>/control.6.exec`. Check the two grants
at PC offsets 0x20 and 0x28, the first redirect, and the retirement cycles
for 0x58 and 0x64. The empty gap is the difference between the last two
cycles minus one. For example, the combined run gives 80 − 73 − 1 = 6.

In `tests/sim/build/study/<name>.json`, pool each event count over all
images. Divide `recoveryBubbles` by `recoveries`, which equals the sum
of `retiredMisses`. The original build redirects at retirement. With
execute-time corrections, `redirects` also includes speculative actions
that never reach retirement within the run. Divide `contention`,
`imbalanced`, `sameBank` and `robFull` by summed cycles. The first two
count ready distributions. The third counts successful pairs from one
bank. The original run has no `imbalanced` counter. Its bank wiring
permits only one grant per bank. All three new results reproduced the
first run's per-image counters and retirement digests exactly.

Across the 22 images, geometric mean IPC increased by 1.57% with global
selection alone, 8.70% with execute recovery alone and 10.67% with both.
The matched ASAP7 flow gives 1,582 ps for global selection and 3,116 ps
for the initial combined version. The exercise below keeps the earlier
redirect while shortening the path that suppresses a younger write.

## Reproduce the ASAP7 comparison

The [physical design scripts](https://github.com/Ypologist/KryptoNyte/tree/b3c8ce52e2dae4f7b61600a40ae6a12a5e11b073/physical_design/asap7)
consume the generated inputs from the exact revisions above. Use the
book's `RTL/Chisel` project at `3f1a54d34e41f80f613398598d867fb327ad218d`
for the scalar and adder generators. The same scalar source lock
applies in this revision. Use the width sources at #56 (unchanged at
#57), ReorderNyte at #57, the five speculative configurations at
#58–60 and the three two-wide policy variants at #61. The public
flow verifies a checksum over the complete set of generated SystemVerilog
files for each core. Use a separate scratch directory for all outputs.

1. Recreate the TT library with `library.py` and the three public NLDM
   files from `asap7sc7p5t_28` commit `f970bd3c3292b79ae4d022a3ec80533534614066`.
   Its SHA-256 is `86f53ce9a8ab73857f4020a5db7dd82694bef2162572c432ecda7c27e22ad0fa`.
   The historical recipe replay in `replay.sh` reports combinational
   ABC delays. The earlier driver file, binary and complete endpoint
   reports could not be recovered. The Chapter 15 adder figures and
   the scalar stage estimates retain their original values.
2. Use `study.sh`, `study.sh check` and `report.py` with the LEF and
   study directory specified in the flow instructions. Yosys 0.52
   (`fee39a3`) and OpenSTA 3.1.0 were used. The 1,000 ps test clock,
   50 ps nonclock input transitions, zero I/O delays and 2 fF output
   loads are in `core.sdc`. Core arrays map to flip-flops and logic.
   The external scratchpads do not contribute timing arcs or area.
3. For the separate illustration of wire and clock effects, run `route.sh` with the matching public ORFS ASAP7 platform at
   `df44b09f7fa26c05714b9670d860253315c9145d` and OpenROAD
   `26Q2-1164-g08f67ee5ec`. Use `physical.py` for the placement,
   clock-tree, global and available extracted rows. The control plot
   divides full setup periods in ps by 1,000 to display ns. Use
   `replay_global.tcl` from the saved clock-tree databases to verify
   internal hold. A global guide alone does not restore the RC model.
   Check `verify_route.tcl` output for placement, full connectivity,
   power-grid and SPEF readback checks before using an extracted row.

Each mapped netlist reproduced byte for byte. The 12 physical comparisons
also reproduced the global guides and slack pairs. The 22-image IPCs
come from the same RTL measurements as the preceding sections.
Use internal setup paths for the comparative clocks. The physical
examples show how wire loads and clock insertion change these paths.
The reported setup and electrical violations preclude a closure claim.


## Reproduce balanced recovery

Use [the tested RTL, harness and reporting revision](https://github.com/Ypologist/KryptoNyte/tree/0d9c8ed47efcd3dd569a5c15def31fdcacfe028f)
and [the paired implementation instructions](https://github.com/Ypologist/KryptoNyte/blob/eb99594512748dc36a585c64e7bcf9595f997e79/physical_design/asap7/BALANCE.md).
The second link includes the documentation commit. Preserve the #61 input
fingerprint and results for `combined`. The new configuration uses the same
two ports, eight rows, 48 names, 64 prediction counters and ordered memory
port. It registers one inclusive age mask and three flags per grant.

```sh
set -eu
(cd rtl/SpecuNyte/rv32i && sbt test)
tests/sim/check_window.sh balanced
JOBS=6 python3 tests/sim/issue_study/window.py balanced
cmp tests/sim/build/study/combined.json tests/sim/build/study/balanced.json
```

All five sbt suites passed. The 40 Spike comparisons at each latency and
five directed ELF pairs passed. The worked example uses cycles 69–73 in
`rtl/SpecuNyte/rv32i/target/balanced/control.6.exec`. Offsets are relative
to `0x80000000`. Both complete 22-image runs matched the prior combined JSON,
including counters and ordered retirement digests. Its SHA-256 is
`77229f9098993c2d8cc1a4fdc53fba05915ed555d87df444d24ae1c6214b78ad`.

For a fresh study set `BALANCED` to the absolute path of
`rtl/SpecuNyte/rv32i/generated/balanced`. Use `study.sh check` to verify all
19 elaborations and mapped netlists. Pass `--balanced` and `--study` to
`report.py` to check every benchmark field. Compare `combined` and `balanced`
with `GLOBAL_ONLY=1 THREADS=2`. The original 18 mapped rows are unchanged.
Replaying both global routes from CTS reproduced the guides and timing.
For `combined` and `balanced` the primary internal periods are
3,116.0417 and 1,775.0016 ps. In both builds these also equal the worst
mapped periods including ports. The estimated total for one pass falls
from 1,138.99 to 648.81 ms with 38 additional flip-flops. The separate
balanced global estimate is 3,942.631 ps including I/O, with −6.553 ps
minimum slack from reset, +55.555 ps internal hold and 385 slew failures.
Detailed routing and extracted parasitics remain limited to the forwarded
scalar design and the two-slot in-order design.

## Historical diagnostic tables

The four archived Nangate45 tables in `04_19_4e_historical.tex` retain the
original numbers and units. The [prior experiment record](https://github.com/glossner/Structured_Computer_Architecture/blob/419929468f7e91275dfb8360a391eb57b208b049/Latex/CHAPTER19.md)
preserves the library, scripts and commands for those 45 nm diagnostics.
Their 10 ns clock and 5 fF load differ from the ASAP7 setup. All current
physical comparisons, including the baselines, use ASAP7.

## Recover the cache tables

The separate `gshare.json` holds measured direct cycles and replayed
miss counts. Add `100 * (imiss + dmiss)` cycles for L1 alone, or
`10 * (imiss + dmiss) + 100 * l64` with L2. Substitute `l128` or
`l256` for the other capacities. Divide by retirements before taking
the geometric mean of just the 19 Embench programs.

The original instruction-only, data-only and symmetric tables also use
the archive's `sim/sim_cache_runner.cpp` and `sim/cache_model.h`. After
the Gshare step, the following rebuilds that runner in a separate object
directory and writes the two profiles under the study directory.

```sh
study="$PWD/tests/sim/build/study"
(
  cd "$study/book/synth/rv32i_pipelined_gshare" || exit 1
  verilator --cc --exe --build -j 4 -O3 -CFLAGS "-O3 -I$ORIGINAL/sim" \
    --Mdir obj_archive --top-module RiscvPipelined -f filelist.f \
    "$ORIGINAL/sim/sim_cache_runner.cpp" -o "$study/book/sim_archive"
)
for image in dhrystone coremark
do
  "$study/book/sim_archive" "$BOOK/src/test/resources/benchmark/$image.bin" \
    0x80040000 2000000 > "$study/$image-archive.json"
done
```

Both profiles matched every field of the corresponding `_O1` records
in `cache_profiling_results.json` except the binary location. For the
symmetric table add both miss penalties to the single direct baseline.
The four-stream plots use the separate archived
`mt_cache_profiling_results.json` with `-O3` and offsets of 0, 317, 783
and 1,429 fetch events. The historical runner increments its count once
per replayed event, so those results describe cycles per event.
The four-stream data were checked against the archived records. They
were not regenerated in the five-core run.

## Replay the D7 call experiment

Revision v1.10.0 adds [two call variants](04_19_4i_fusion.tex) to
the single-thread results. Both branch directly from the
[D7 control](https://github.com/Ypologist/KryptoNyte/tree/cf96c53c486a8f6eac3fd42c0d21c43dc986346a).
Neither is part of the SMT machine. The [RV32I v2.1 control transfer
discussion](https://docs.riscv.org/reference/isa/v20260120/unpriv/rv32.html)
describes fusion opportunities with the same link register throughout.

* [The original census](https://github.com/Ypologist/KryptoNyte/commit/c03723ea21b2b44f8a7f1f1029b06d9581918826)
  scans linked words and dynamically adjacent retirement records.
  The [22 rows](chapter19/calls/census.csv) cover 236,802,283 retirements.
  Zero static and zero dynamic opportunities leave the fraction of
  eligible pairs actually fused undefined. A direct JAL in a linked
  file alone does not establish relaxation.
* [F1](https://github.com/Ypologist/KryptoNyte/commit/9497fea949de216f2367c8c01881c8499ab81a5b)
  prepares the call at dispatch and keeps the upper issue grant.
  [F2](https://github.com/Ypologist/KryptoNyte/commit/bab6d4210f7e024e4c3ac6883a0a01338f4b6bfd)
  splits target addition across reservation and rename. Both retain
  the 32-slot window, 64 names, four banks and D7 memory and predictor.
  See [the engineering record](https://github.com/Ypologist/KryptoNyte/blob/b4cf8f09a1acbdfcf9b0a52f549e44e23a4b69ed/physical_design/asap7/FUSION.md)
  for the pipeline changes and full replay commands.
* [FusionPrecisionSpec](https://github.com/Ypologist/KryptoNyte/blob/135ffda3d12060430cae7f12e077cece6c5cf15d/rtl/DeepNyte/rv32i/src/test/scala/scabook/riscv/FusionPrecisionSpec.scala)
  supplies the aligned, misaligned, fetch-fault and shared-port traces.
  From the proposed #71 checkout run
  `(cd rtl/DeepNyte/rv32i && sbt 'testOnly *Fusion*PrecisionSpec')`.
  Use the lines beginning with `CALL`. The first active clock is 1.
  These checks do not cover asynchronous interrupts.
* The [66 suite cases](chapter19/calls/suite.csv) retain image and
  architectural digests and counters. [The 18 controls](chapter19/calls/controls.csv)
  use three ELFs, two memory policies and three designs. Relaxation
  off and on use the same Clang object and different linked images.
  The dense example in the chapter uses zero extra waits. For the
  first call compare the `no-relax.0.drain.trace` and
  `no-relax.0.fusion2.trace` files in the call test output. Look at
  PC offsets 0x2c, 0x30 and 0x0c. The small ELFs are excluded from
  every suite aggregate.
* [Timing](chapter19/calls/timing.csv) and [122 register groups](chapter19/calls/stages.csv)
  record the synthesis identities, endpoints and limits. Clock-to-Q,
  individual cells, setup and slack are printed to four decimal places
  in ps. Use slack to compute periods. Summing rounded cells may
  differ in the last digit. Both variants miss 666.667 ps.
  The new completion write costs time even when no pair retires.

Use a separate checkout at #71 and a fresh absolute `scratch` path
for the linked engineering recipe. Leave the earlier `drain.json`
in the main study untouched. The call runs add three fields to that
record and reproduce all prior counters. From the book root compare
the regenerated data and add just the two new report directories to
the collection described below.

~~~bash
for file in Latex/chapter19/calls/*.csv; do
  cmp "$file" "$scratch/tables/$(basename "$file")"
done
for model in fusion fusion2; do
  ln -s "$scratch/mapped/$model" "$MAPPED/$model"
done
~~~

[The table generator](chapter19/call_tables.py) verifies identities,
counts, per-image metrics, path groups and exact control pairings.
Version 1.10.0 contains 43 configurations with 41 mappings,
two unmeasured entries and 755 image cases. The original one-step
multiply timeout remains the only incomplete case.

## Replay the D7 indexed-load experiment

Revision v1.11.0 connects [instruction fusion in Chapter 16](04_16_fusion.tex)
to [a second experiment](04_19_4j_indexed.tex). A linked call pair was
absent from the 22 images. Count adjacent dependent data operations
on exactly those retirements before choosing a different optimization.
The same four-wide D7 control is used throughout. No SMT or call option
is active in this comparison.

* [The dynamic census](https://github.com/Ypologist/KryptoNyte/commit/d351157215fc85529eee2f74cdd6ea08640f6213)
  checks stream length and digest before accepting a count. The
  [242 rows](chapter19/indexed/census.csv) are eleven overlapping
  classifications per image. Sites are distinct producer PCs in pairs
  actually executed. This is not a scan of all linked instructions.
  [Synthetic records](https://github.com/Ypologist/KryptoNyte/commit/b23b2f520ecdbec44e548d003c1055390a1b64d1)
  cover adjacency, dependence and classification boundaries.
* [The Chisel change](https://github.com/Ypologist/KryptoNyte/commit/dfd2a8d79f24a87c6c370adaad6475cff86de53c)
  adds `Window.indexed` to `RiscvSpeculative.scala`. `IndexedPair.encoding`
  and `indexedPairs` test the two words during reservation and retain
  the decision across rename. Instead of a second pending issue bit,
  `indexedSlots` stores one descriptor for each possible load lane
  per row. `indexedHead` and `plan` reuse the preceding completion
  data at the head. The earlier ADD keeps its separate physical tag.
  [The simulator](https://github.com/Ypologist/KryptoNyte/commit/82dd4e73777584e442c6cb4dbefdd417b1cede58)
  observes `indexedRetired` only on a successful load commitment.
  The [suite](chapter19/indexed/suite.csv) includes actual speculative
  grants, enabled fetch edges, architectural retirements and retired
  groups. Across all runs ISA IPC uses 236,802,283 instructions per
  design. Use the sum of cycles for the aggregate ratio and the
  geometric mean of the 22 individual IPCs for the end table.
* [The precise retirement test](https://github.com/Ypologist/KryptoNyte/commit/de1271824c65a3d10a258751695bc7318c58465b)
  drives delayed memory, same and distinct destinations, strict and
  byte-window accesses, faults, reset and squash. To reproduce the
  printed edges run `sbt 'testOnly *IndexedPrecisionSpec'` in
  `rtl/DeepNyte/rv32i`. Compare `loadError`, `misaligned` and
  `storeError` with the successful same-destination run.
  [Three purpose-built kernels](https://github.com/Ypologist/KryptoNyte/commit/0ae3adf0249fd516aa952e75a0e943719fefd9a7)
  check the surviving grants and Spike streams. Compare the first
  four records at PC suffixes 20, 24, 28 and 2c in
  `index_chain.0.{drain,indexed}.trace`. The [twelve tests](chapter19/indexed/controls.csv)
  are separate from every cumulative result.
  [Named assembly objects](https://github.com/Ypologist/KryptoNyte/commit/a370ba8563f48f5fc7e0ff58330d4e63d11dd81c)
  make the ELF file symbols reproducible. Three clean builds with
  GNU RISC-V GCC 14.2.0 gave identical whole-file digests. The old
  random temporary names changed no loaded bytes or trace events.
* Compare the [two mappings](chapter19/indexed/timing.csv) and
  [82 endpoint group maxima](chapter19/indexed/stages.csv). The
  shared critical path from `pending_1[2]` to `read_1_u_decoded_op_pc[0]`
  takes 45.1719 + 590.4751 + 20.8924 ps, including 227.5086 ps of
  buffers in the middle term. The maximum fanout on the path is ten.
  Both all-path reports show `pending_2[3]` to `events_pending[4]`.
  At 656.5394 ps register to register the suite saves 1.178 ms.
  The 7.02% cell-area cost keeps the change optional.

Follow the [exact commands and tools](https://github.com/Ypologist/KryptoNyte/blob/a370ba8563f48f5fc7e0ff58330d4e63d11dd81c/physical_design/asap7/INDEXED.md#reproduce)
in a separate build with a fresh `scratch` path. Keep the original
D7 cycle-study JSON without the instrumentation fields. The
[report](https://github.com/Ypologist/KryptoNyte/commit/604564f28a0675ea3872e3ddcc3b45924fcb0adf)
emits five small CSVs. From the book root compare them and add only
the extra mapped design to the collector.

```bash
for file in Latex/chapter19/indexed/*.csv; do
  cmp "$file" "$scratch/tables/$(basename "$file")"
done
ln -s "$scratch/mapped/indexed" "$MAPPED/indexed"
```

[The checker](chapter19/indexed_tables.py) verifies the new and
baseline images, trace hashes, control signatures, cycle counts,
stage budgets, area and time. Version 1.11.0 covered 44 profiles,
42 mappings and 777 program cases. Two profiles lack measurements.
The original multiplier timeout remains visible in the 777 cases.

## Replay the D7 retirement experiment

The [retirement section](04_19_4l_retirement.tex) follows the
[compiler study at b98d10a](https://github.com/glossner/Structured_Computer_Architecture/tree/b98d10a2a72a245fc4b8a1fb8aaf404d5dd3b340/Latex/chapter19/ilp).
Both D7 options use the original single-thread issue banks, predictor,
memory port and 32-slot window. Both disable fusion. The baseline is
[the D7 control](https://github.com/Ypologist/KryptoNyte/tree/cf96c53c486a8f6eac3fd42c0d21c43dc986346a).
The #73 branch preserves the mapping inputs for this control.

* [Stream](https://github.com/Ypologist/KryptoNyte/commit/374a3d7972766e455519f47f6425d3ec77c4b501)
  changes `sampleRow` in `RiscvSpeculative.scala` to select the next
  snapshot on a pop. The [timing evidence](chapter19/retirement/stages.csv)
  shows the long recovery-to-eligibility path. The design uses fewer
  cycles on the 22 images but loses 14.85% in estimated elapsed time.
* [Sustained](https://github.com/Ypologist/KryptoNyte/commit/86c8452e7a8974bb85bda9ba81fef67b3a7ece14)
  registers `promised`, allows guaranteed replacement at full occupancy
  and increases the physical file to 80 names. The [independent and
  dependent controls](chapter19/retirement/controls.csv) measure the
  effect on peak bandwidth and on a true dependency. Follow the
  [first 33 cycles](chapter19/retirement/timeline.csv) edge by edge.
* The [wraparound checks](https://github.com/Ypologist/KryptoNyte/commit/6df4823b5e617419c486133f11a2b54d24c67b38)
  in `SpeculationSpec.scala` test a taken branch and a delayed store
  fault at each lane of the first reused row. The [memory trace](chapter19/retirement/memory.csv)
  comes from `speculation.S` with six waits. Each mode passed 40 Spike
  ELF comparisons at each response setting and four directed ELFs at
  both settings. The retirement interface assumes an always-ready sink.
* [Per-image evidence](chapter19/retirement/suite.csv) compares
  full retirement digests within each build. [Programs](chapter19/retirement/programs.csv)
  gives modeled microseconds for both [clock boundaries](chapter19/retirement/timing.csv).
  [Totals](chapter19/retirement/totals.csv) separates the original 22
  from the matched 21 O1 and 21 O3 programs. The DSP image has no
  matched O3 build. The experimental unrolling trial remains a separate
  compiler control. No new timing claim uses a routed clock.
* [Observer counts](chapter19/retirement/observer.csv) use the
  [original definitions](chapter19/ilp/README.md#reading-the-counts)
  plus the guaranteed pops and simultaneous full-row exchanges.
  On the original images Sustained removes 60,410,755 discards and
  saves 8,999,149 cycles. Its simulator logs matched all 22 uninstrumented
  runs byte for byte. Issue and backpressure counters overlap the
  exclusive retirement states.

Follow the [exact design, test and mapping replay](https://github.com/Ypologist/KryptoNyte/blob/26d9f79c87e7ebcb40d4be4e0e485c8dde175a47/physical_design/asap7/RETIREMENT.md#reproduce)
at #73 with the compiled inputs from the [ILP replay](chapter19/ilp/README.md).
Keep its scratch path as `W`. Back in the book root, add the two
new mappings to the directory used by the cumulative collector.
Use the separate #70 checkout for the collector's `--code` input
because it includes the SMT reports. Use the same TT library and LEF.

```sh
set -eu
for f in controls memory observer stages suite timeline timing; do
  cmp "$W/retirement/$f.csv" "Latex/chapter19/retirement/$f.csv"
done
for mode in stream sustained; do
  ln -s "$W/mapped/$mode" "$MAPPED/$mode"
done
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

The [table generator](chapter19/retirement_tables.py) checks both
cohorts against the previous D7 records and the report inputs before
recomputing the nine totals, 129 individual times and the
[printed rows](chapter19/retirement.tex). Version 1.13.0 covered
46 configurations, 44 mappings and 821 program cases. These
include one historical timeout. Two configurations lack measurements.


## Replay the D7 target and recovery experiments

Version 1.14.0 extends [the chapter](04_19_4m_targets.tex) with one
question. How much time can a change to the next address save on the
same images? Hold the 32 slots, 80 physical names, direction counters,
first predicted transfer per four-word packet, external memory model
and in-order retirement fixed. These are separate proposed revisions.
The pinned textbook snapshot stays at `textbook-rv32i-v1.0.0`.

1. From the same [compiler inputs](chapter19/ilp/README.md) and
   [retirement controls](#replay-the-d7-retirement-experiment), follow
   [the replay and mapping commands](https://github.com/Ypologist/KryptoNyte/blob/8d05b441018af9206e405675f831643fa9243faf/physical_design/asap7/BTB.md#reproduce)
   on #74. Use the slot accounting command in that document as well.
   Replay all 64 prior traces, including the unrolling trial, for sizing.
   Run hardware on 22 originals and the 21 source-backed O3 images.
   [BTB-D](https://github.com/Ypologist/KryptoNyte/commit/64d796f3fdd61aefe404559a6999c868844b76a2)
   recognizes JALR in decode.
   [BTB-F](https://github.com/Ypologist/KryptoNyte/commit/26bfb082d6efbb14127bd785a46114a6305630c5)
   moves that test to fetch. Compare the entire `runs.csv` files.
2. Follow [the depth and stack commands](https://github.com/Ypologist/KryptoNyte/blob/82d8656fe41a6ea7a436fa23f0b051c203abd60e/physical_design/asap7/RETURNS.md#reproduce)
   on #75 with the same scratch directory.
   [Both](https://github.com/Ypologist/KryptoNyte/commit/a382724dcb486f6a3fa78dff8b5511453d292c6e)
   uses the table as a fallback.
   [RAS](https://github.com/Ypologist/KryptoNyte/commit/042b8ad170750e7a20cbe8b7f3b1c88579f851e4)
   uses just the eight-entry return-address stack. Preserve the
   `speculation.6.exec` file from the stack run.
3. Follow [the early-fetch commands](https://github.com/Ypologist/KryptoNyte/blob/75cb9a87beab48ce8309e9cbb7d120c7a2235840/physical_design/asap7/AHEAD.md#reproduce)
   on #76. [Ahead](https://github.com/Ypologist/KryptoNyte/commit/cd7f280df4131995f0099ac8f271ea7ed3b5a344)
   admits a corrected packet at ordered cleanup.
   [The observer](https://github.com/Ypologist/KryptoNyte/commit/e159acac98d1666c8e5cbb54f7ee4b67c21246d9)
   records unfinished controls before simultaneous row replacement.
   Use the same unmodified simulation objects. For distinct checkouts,
   supply `--generated` with a directory of links to each generated mode
   and `--targets` with links to the two directed execution directories.

The [profile](chapter19/targets/baseline.csv),
[sites](chapter19/targets/sites.csv), [reuse distances](chapter19/targets/reuse.csv),
[sweep](chapter19/targets/sweep.csv) and [return replay](chapter19/targets/ras.csv)
describe committed streams. [Depth](chapter19/targets/depth.csv) records
architectural link hints. No out-of-order hardware result is inferred
from these files. For example, a last-target hit may still be stale.
The [stage budgets](chapter19/targets/stages.csv) and
[clock paths](chapter19/targets/timing.csv) are pre-layout ASAP7 TT
estimates. [The timeline](chapter19/targets/redirect.csv),
[control occupancy](chapter19/targets/window.csv) and
[hint counts](chapter19/targets/steering.csv) come from simulation.
The [issue accounting](chapter19/targets/slots.csv) covers D7 and Sustained.

To compare the five maps and workload reports with the checked files,
set `W` to the common experiment root and `MAPPED` to the cumulative
directory. Use the final #76 report as `$W/results`. The separate
`drain` rows already appear in the retirement experiment.

```sh
set -eu
data=Latex/chapter19/targets
for mode in btb btbif ras stack ahead; do
  ln -s "$W/mapped/$mode" "$MAPPED/$mode"
done
for f in baseline sites reuse sweep ras depth; do
  cmp "$W/profile/$f.csv" "$data/$f.csv"
done
for f in timing stages redirect steering window; do
  cmp "$W/results/$f.csv" "$data/$f.csv"
done
grep -v '^drain,' "$W/results/suite.csv" | cmp - "$data/suite.csv"
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

[The generator](chapter19/target_tables.py) checks all 258 stream
records against the compiler evidence and all five new clocks against
the collection. It derives [per-program times](chapter19/targets/programs.csv),
[cohort totals](chapter19/targets/totals.csv),
[recovery accounts](chapter19/targets/accounts.csv) and the
[printed rows](chapter19/targets.tex). Relative time and speedup use
Sustained on the same build. The final cumulative comparison keeps
`issue1` as its common reference. Version 1.14.0 had 51 configurations,
49 mapped designs and 931 cases with one historical timeout.


## Replay the D7 accounting and product experiments

Version 1.15.0 adds [the chapter section](04_19_4n_products.tex).
The code revisions above are proposals. All times in the comparative
tables multiply measured cycles by the unrounded ASAP7 TT register
period of that particular circuit. Interface diagnostics include ports.
The 666.667 ps engineering target is a comparison point.

### Recovery controls and calibrated replay

1. Start from [Ahead](#replay-the-d7-target-and-recovery-experiments).
   Follow [Checkpoint](https://github.com/Ypologist/KryptoNyte/blob/7bb062f6403e5c6144a85a06e1d3e473c0550820/physical_design/asap7/CHECKPOINT.md)
   and [Prefix](https://github.com/Ypologist/KryptoNyte/blob/a564edfeb4b39f8b5c92b2d8781180717d237805/physical_design/asap7/PREFIX.md).
   Compare the [delayed-load trace](chapter19/repair/timeline.csv),
   [86 executions](chapter19/repair/suite.csv), [timings](chapter19/repair/timing.csv)
   and [path families](chapter19/repair/stages.csv). Each cycle,
   retirement digest and reported event agrees across those two controls.
   A correction can be superseded before its own retirement. The final
   checks distinguish issued, canceled and surviving corrections.
2. Return to the original four-wide D7, before any of those changes.
   Generate the [ILP inputs](chapter19/ilp/README.md) and run the
   [replay commands](chapter19/d7audit/README.md). The timing model
   preserves the architectural dependence stream and models discarded
   work using the image. Its [calibration list](chapter19/d7audit/calibration.csv)
   compares 47 measured counters per input. A schedule with perfect
   control or byte-address knowledge is a diagnostic assumption.
3. Use [the slot accounts](chapter19/d7audit/conservation.csv) with the
   documented precedence. The three separate ledgers each sum to
   `4 * cycles`. [All 1,634 image/settings](chapter19/d7audit/model.csv)
   and three cohort aggregates per setting retain integer counts.
   [Programs](chapter19/d7audit/programs.csv) shows readiness and IPC.
   [Interventions](chapter19/d7audit/attribution.csv), [interactions](chapter19/d7audit/overlap.csv)
   and [time ranks](chapter19/d7audit/rank.csv) use the stock mapped period
   only to translate changes in cycle count. The earlier finite-window
   schedules in [bounds.csv](chapter19/d7audit/bounds.csv) use a different
   latency and memory-order model. No replay-only setting appears in the
   processor summary.
4. [fir.py](chapter19/d7audit/fir.py) checks the archived 16-sample filter
   and dot accumulations and the three longer RV32I schedules. Check all
   [six intervals](chapter19/d7audit/fir.csv). The 356-byte RV32I and
   316-byte Zmmul images are separate binary controls. There is no
   verified rebuild of either, or matched FFT in this set.

### Hardware multiply and compound issue

Use the [input and build instructions](https://github.com/Ypologist/KryptoNyte/blob/1676f2068d4efa0cde1cefa984ec77d9230ff1fb/tests/sim/issue_study/d7mul/README.md)
from an external directory with fresh space for the simulations.
Keep separate source trees for every timed design. Start each gate
at its KryptoNyte root, with `bash tests/sim/check_window.sh` followed
by `d7mul`, `mul4`, `mulflow` or `muladd` as appropriate.
The checker invokes sbt, emits SystemVerilog, lints, runs Verilator
and compares 40 RV32I and four Zmmul cases with Spike both immediately
and under variable waits. The four multiply ELFs cover low and signed,
mixed and unsigned high products. The tested educational memory and
trap interfaces do not constitute privileged or whole-ISA certification.

| Change record | Evidence retained here |
|---|---|
| [Shared unit](https://github.com/Ypologist/KryptoNyte/blob/0e41e263f96332c09a7616fe18cadf9d76f53c4f/physical_design/asap7/D7MUL.md) | [RV32I and Zmmul runs](chapter19/products/shared.csv), [shared arithmetic](chapter19/products/one-micro.csv) |
| [Local cuts A, B and C](https://github.com/Ypologist/KryptoNyte/blob/dad79a2cf40d6016fb231e53b50076b73aedca2d/physical_design/asap7/MUL4.md) | [Seven pilots per cut](chapter19/products/pilots.csv), [six diagnostics per cut](chapter19/products/micro.csv), [stage paths](chapter19/products/stages.csv), [C program traces](chapter19/products/local.csv) |
| [Sustained exchange on C](https://github.com/Ypologist/KryptoNyte/blob/deeb75f61ec8db505ceea753d5824cdb5fef6896/physical_design/asap7/MULFLOW.md) | [Flow receipts](chapter19/products/flow/flow.csv), [156 event distributions](chapter19/products/flow/cadence.csv), [53 opportunity profiles](chapter19/products/flow/pairs.csv) |
| [Internal MUL and ADD](https://github.com/Ypologist/KryptoNyte/blob/1676f2068d4efa0cde1cefa984ec77d9230ff1fb/physical_design/asap7/MULADD.md) | [Pair receipts](chapter19/products/flow/pair.csv), [compiled FIR events](chapter19/products/flow/filter.csv), [stage paths](chapter19/products/flow/stages.csv), [stream comparisons](chapter19/products/flow/time.csv) |

The paired compiler set contains CoreMark 1.0, Dhrystone 2.1 and 19
Embench-IoT 1.0 programs at each of `-O1` and `-O3` with Clang 21.1.8.
Only the ISA changes within a build pair. For example, an O1 comparison
uses `-march=rv32i` and `-march=rv32i_zmmul` with `-mabi=ilp32`,
identical linker, linker script, libraries, harness, inputs, warm-up
and correctness checks. Retain the original RV32I support archives.
Product helpers in library code can remain. The two ISA builds have
different instruction streams. Compare the same program validation
and input, then match code and all ordered retirements across the
hardware variants of each build. Replay PC, instruction, destination,
register value, memory address, write mask and enabled bytes. The
mailbox and dynamic count are checked against Spike. The two FIR
programs per ISA additionally validate all 1,024 result stores and
receive a full Spike PC, instruction and register-result comparison.

Use [the cohort table](chapter19/products/cohorts.csv) and
[294 individual measurements](chapter19/products/suite.csv) for the
same-work comparison. IPC divides total instructions by total clocks.
GM weights the 21 individual ratios equally. Normalize elapsed time
within each build level. `reg_us` and `all_us` use the two separately
reported periods. A program's periods are never averaged across
designs. [The detailed initial comparison](chapter19/products/time.csv)
includes the additional FIR intervals and archive. The
[five-variant totals](chapter19/products/flow/totals.csv) separate
eligible, granted and retired pairs. Counts of internal computations
subtract each linked retirement once and preserve the ISA stream.
A and B have only the pilot, rate and archive checks. Neither enters
the 21-program comparison.

To verify a new run against the supplement, keep the directories
from the KryptoNyte instructions and run this from the book root.
The local trial parent holds subdirectories 1, 2 and 3. The last
two positional arguments identify the measured Flow and Pair trials.
The [window comparison](chapter19/products/window/README.md) adds
the measured Flow64 and Pair64 trials with `--window`.

```sh
python3 -B Latex/chapter19/products/verify.py "$OUT" "$trialroot" "$F" "$P"
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19
```

At v1.15.0 there were 44 single-thread RV32I mappings, 13
hardware-multiply mappings and two entries without matching runs.
The 981 cumulative cases retain the original timeout. The 210 compiler
comparisons, separate filter diagnostics and multithreaded batches
have their own denominators.

## Replay the issue and retirement audit

Version 1.16.0 adds [the chapter section](04_19_4o_cadence.tex),
[the data and complete replay instructions](chapter19/throughput/README.md)
and three separate proposed code changes. The gate for each new
single-thread setting includes Chisel simulation, Verilator lint and
40 + 40 RV32I comparisons against Spike. The second pass varies memory
response latency. Solo uses the existing per-hart checks.

| Proposed change | Hardware and evidence | Key result |
|---|---|---|
| [#83](https://github.com/Ypologist/KryptoNyte/pull/83) | [Relay and Tag](https://github.com/Ypologist/KryptoNyte/blob/02fb96469d66876ef0f6092d33ee1c03080bddc9/physical_design/asap7/RELAY.md) | Same two-clock RAW recurrence and identical counter logs on 43 images. Only Tag improves summed estimated time. |
| [#84](https://github.com/Ypologist/KryptoNyte/pull/84) | [Solo](https://github.com/Ypologist/KryptoNyte/blob/18893f5408fd0cd589b17b90ebd7b3698786e550/physical_design/asap7/SOLO.md) | Sustains four independent ADDIs at all active counts. The longer two-context period outweighs the mixed-batch cycle saving. |
| [#85](https://github.com/Ypologist/KryptoNyte/pull/85) | [Credit](https://github.com/Ypologist/KryptoNyte/blob/224bffe63043c148542ab549ce72aa7d63e05f03/physical_design/asap7/CREDIT.md) | Retimed's seven-group limit disappears. No workload repays the wider tags and longer clock. |

The new study retains 210 grant and retirement histograms, 252
sample edges, 126 block-code reconciliations, 28 long-run hart
histograms, 301 single-thread software runs including controls and
56 shared-job results. Eleven mapped configurations account for
422 nonoverlapping register families. First compare the fixed 22,
then compare the same 21 rebuildable programs. The two suites
have different denominators. The 64-name replay is the existing
Retimed configuration with its own hashes in the supplement.

The cumulative table now covers 48 single-thread RV32I mappings,
13 hardware-multiply mappings and two entries without matched runs.
Of 1,069 cases, 1,068 finish. The original historical multiplier
timeout stays visible with no time or IPC. The chapter retains the
earlier release pin and uses no new power measurements.

## Replay SimulNyte

Revision v1.9.0 adds an [SMT teaching section](04_19_4h_smt.tex).
[SimulNyte 1](chapter19/rv32i.tex) belongs to the single-thread cohort.
The [equal-work tables](chapter19/smt.tex) keep concurrent workloads
separate. The previous v1.8.1 precise-exception trace, D7 experiment,
scalar listings and release pin remain in place. The proposed hardware
and measurements have not been released.

### Distinguish sharing from duplication

Start with [D7 at #68](https://github.com/Ypologist/KryptoNyte/tree/cf96c53c486a8f6eac3fd42c0d21c43dc986346a).
In [the shared D7 window](https://github.com/Ypologist/KryptoNyte/blob/ac8ed3cf21798bf77bdd26d6871f969902bec94a/rtl/SpecuNyte/rv32i/src/main/scala/scabook/riscv/RiscvSpeculative.scala)
trace how `admitted` guards prefix acceptance, `grant` qualifies
dequeue and the pipeline carries the local tag. In
[the new top](https://github.com/Ypologist/KryptoNyte/blob/ac8ed3cf21798bf77bdd26d6871f969902bec94a/rtl/SimulNyte/rv32i/src/main/scala/scabook/riscv/RiscvSimul.scala)
compare the loop over harts with the loop over four banks. Only the
latter creates execution lanes. A hart can win multiple banks. Its
private map, PRF, eight four-slot ROB rows, load/store state and 64
predictor counters survive another hart's cleanup. Inspect
[the directed fault test](https://github.com/Ypologist/KryptoNyte/blob/ac8ed3cf21798bf77bdd26d6871f969902bec94a/rtl/SimulNyte/rv32i/src/test/scala/scabook/riscv/IsolationSpec.scala).
The printed issue masks on cycles 16 and 17 are `8,0,2,0` and
`2,0,13,0`. At 24 a store error stops H0 from changing memory.
H0's stopped bit is visible on 26. H2 retires a store on 25 and a
load on 27. H1's skipped word never writes.

The [hardware recipe](https://github.com/Ypologist/KryptoNyte/blob/ac8ed3cf21798bf77bdd26d6871f969902bec94a/rtl/SimulNyte/rv32i/README.md)
starts with `tests/sim/check_simul.sh`. All 240 single-active-hart
runs matched D7's per-cycle retirement files. All 480 concurrent
architectural hart-runs and 24 directed hart-runs matched their own
Spike signatures and streams at immediate and variable latency. During
memory waits the external store or load must retain its owner and
payload. The gate reconstructs strict memory records and checks the
actual number of wait cycles. The 40 architectural cases and the
four directed programs do not establish certification or side-channel
isolation.

### Repeat the measurement

Use the exact [reporting checkout](https://github.com/Ypologist/KryptoNyte/tree/d24730626f61327635bdbbe1ccb16a15d9a96756).
The checked inputs are the same RV32I images from the width study.
Follow the [recipe](https://github.com/Ypologist/KryptoNyte/blob/d24730626f61327635bdbbe1ccb16a15d9a96756/physical_design/asap7/smt/README.md)
through the simulation, mapping, stage and activity commands, using
the same external scratch directory. The [engineering record](https://github.com/Ypologist/KryptoNyte/blob/d24730626f61327635bdbbe1ccb16a15d9a96756/physical_design/asap7/smt/RESULTS.md)
reports the path decomposition and exact control. From the book root
compare every regenerated table.

~~~bash
for file in Latex/chapter19/smt/smt-*.csv; do
  cmp "$file" "$scratch/tables/$(basename "$file")"
done
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
~~~

* [Hart rows](chapter19/smt/smt-harts.csv) record 202 measured jobs
  and 1,856,676,733 actual retirements. Per-hart IPC uses time until
  the job finishes. Lateness in cycles and estimated milliseconds
  compares service with the same image alone. Projected start and
  finish include previous batches of the same four-job list.
* [Batch rows](chapter19/smt/smt-batches.csv) cover 94 launches. The
  longest job sets makespan. Jain's index compares service rates
  relative to each job's own baseline. Fast jobs leave their hart idle.
  Independent batches may run concurrently on the simulation host.
* [Work rows](chapter19/smt/smt-work.csv) use repeated homogeneous
  batches for the 88-job comparison. This is an equal-work calculation,
  with 947,209,132 retired instructions per configuration. For a mixed
  list, start consecutive groups of one, two or four jobs. Sum measured
  batch durations with a barrier and no modeled relaunch overhead.
  These are separate four-job comparisons. Never add their retirements
  to the 88-job denominator.
* [Timing](chapter19/smt/smt-timing.csv) and [119 register groups](chapter19/smt/smt-stages.csv)
  give the independent periods, area, limiting pins and delay budgets.
  The register-to-register limit of 911.9418 ps on four harts precedes
  a 1009.7224 ps all-path limit at retirement data bit 16. A single
  context matches D7 cycles but has a different mapped clock.
* [Energy](chapter19/smt/smt-energy.csv) applies only to six verified
  Dhrystone and software DSP batches. In a separate 500 MHz, 2 ns
  pilot, OpenSTA used observed high fractions and toggle counts on
  every cell driver and non-clock input. Two runs reproduced the
  activity hashes and reported totals. Multiply total watts by cycles
  and 2 ns, then divide by the number of copies for nJ/job.
  The model omits glitches, external memories, distribution of the
  clock and routed wiring. It gives no suite-wide power result.

| List | Job 0 | Job 1 | Job 2 | Job 3 |
|---|---|---|---|---|
| Compute | aha-mont64 | crc32 | nettle-sha256 | nettle-aes |
| Control | nsichneu | huffbench | statemate | slre |
| Data | nettle-aes | sglib-combined | nettle-sha256 | picojpeg |
| Varied | coremark | crc32 | nettle-aes | nsichneu |

Each mix contains several instruction classes. For example, `nsichneu` has many loads as well as branches.
[The table generator](chapter19/smt_tables.py) checks per-image identity,
work, schedule, ratios, timing budgets and energy before typesetting.
For a new SMT machine keep the hardware quotas explicit and add its own
clock, area, jobs, tests and batch definition. Keep a different image
set or ISA in a separate cohort.

## Reproduce and extend the final processor tables

The [configuration list](chapter19/processors.csv) covers the implemented
Chapter 19 designs. [summary.csv](chapter19/summary.csv) gives the totals,
[execution.csv](chapter19/execution.csv) the absolute and relative times
for individual images, and [records.json](chapter19/records.json) the
measured inputs. Recompute the tables from a book checkout with Python
3.10 or newer. No simulator, tools from the physical design flow or
benchmark binaries are needed for this step.

```sh
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

### Choose the comparison boundary

Use Yosys 0.52 and ABC with the fixed `core.abc` mapping and OpenSTA
3.1.0 with `core.sdc` at ASAP7 RVT typical–typical, 0.70 V and 25 °C.
The clock is ideal. Nonclock inputs have 50 ps transitions. Both I/O
delays are zero. Each output has a 2 fF load. The netlist includes
standard-cell arrays. It excludes external memory and wire RC.
The 1,000 ps period provides a common reference for setup slack.
The staged scalar has +9.0570 ps register setup slack at this test point.
Both Staged 1 and Retimed miss the 666.667 ps design goal.
S2, S3, D7 and Sustained fit that register budget. Stream misses it. Read the exact internal and
all-path periods in [timing.csv](chapter19/timing.csv).

The [public STA script](https://github.com/Ypologist/KryptoNyte/blob/0d9c8ed47efcd3dd569a5c15def31fdcacfe028f/physical_design/asap7/mapped.tcl)
writes two reports on the same constrained netlist.

| Source | Boundary | Use |
|---|---|---|
| `r2r.rpt` | `report_checks -from [all_registers] -to [all_registers] -path_delay max` | Primary period, MHz, rate, elapsed time and all normalization |
| `overall.rpt` | `report_checks -path_delay max` including inputs and outputs | Interface diagnostic, with its own start and end pins |

The source revision's `report.py` also exports `proxy_MHz` and
`proxy_MIPS` using the full interface. The textbook collector reads
`r2r` and `overall` separately and never uses those proxy fields in its
arithmetic. The [earlier all-path dataset](https://github.com/glossner/Structured_Computer_Architecture/tree/5f3130a201a6dd1dfd53a09f0d1c3771a631e9fa/Latex/chapter19)
remains available for comparison. The RTL, netlists, input hashes,
cycle counts and validation outcomes did not change.

Eleven single-thread builds have stricter interface limits. Instruction inputs drive
the worst setup paths on `fe` and `zfe`. Allocation event bit 2 is
the limiting output on `pair32`, `quad32` and `quad64`. D7, D7 index, local B and C, and Flow
have a slower pending-count output. SimulNyte 1 is limited at a retirement data pin. The printed
equals sign means the two periods coincide. A system using these ports
must account for the interface paths, external memory and clock
distribution before adopting a frequency.

### Read the numbers

* The RV32I reference is `issue1`, the one-slot version of the width
  study. The 44 designs each retired 236,802,283 instructions across
  the same 22 images. Each run starts from reset and stops at the
  first nonzero mailbox store. Each of the five scalar designs was
  replayed twice. The 15 previously reported scalar counts reproduced.
  Scalar runs check image identity, result and retire count. The 39
  later designs also agree on a retirement digest per image.
* Use `mapped_r2r_period_ps = 1000 - r2r_slack_ps` and
  `mapped_r2r_MHz = 10^6 / mapped_r2r_period_ps`. The fields
  `mapped_all_period_ps` and `mapped_all_MHz` appear alongside them
  for diagnosis. Placement, global routing and extracted results stay
  in the physical design section. No clock implies timing closure.
  For one image, `time_us = cycles * mapped_r2r_period_ps / 10^6`. The reported
  `total_ms` sums each time once and divides by 1,000. Use unrounded
  periods throughout. Divide each total by the reference total to
  normalize time. Invert for speedup. Weighting each image equally
  instead yields `geomean_speedup`, a different statistic.
  `geomean_Minst_s` multiplies geometric mean IPC by that design's
  own MHz. It is a rate estimate and never enters the time calculation.
* The 13 Zmmul rows in the archive comparison use `dsp_bench.bin` with `zfe` as reference.
  Each valid run retires 804 instructions and writes 1,809. Both existing
  Zmmul sbt tests default to the split multiplier. Their printed time
  estimates use assumed periods. Explicitly disabling the split in the
  four-stage forwarded pipeline (`zmul`) selects zero from the absent
  second stage on bypass and writeback. The probe `6 * 7 + 1` writes 1
  instead of 43 with both zero and four intervening NOPs. The DSP run
  times out at 500,000 cycles. Its mapped clock is diagnostic only.
  The proposed repair (`zmulfix`) keeps exactly this image and selects
  the split result only when that stage exists. Its ordinary ALU result
  feeds both bypasses and writeback. The launcher checks nine unchanged
  RTL controls and explicitly requires distinct one-step builds. All
  twelve probes on the other six designs must return 43.
* The forwarded repair and the split design each took 999 cycles.
  The repaired build has 27,479 mapped cells, 1,500 flops and
  2,958.12 µm² of cell area. The launch at `ex_mem_pc[2]` and capture
  at `id_ex_rs1Data[2]` give 2,856.0623 ps for both timing boundaries.
  Its 350.1324 MHz estimate gives 2.8532 µs. The split version needs
  2.2035 µs. These times use actual cycles and mapped clocks. None of the
  old stage-budget clocks enter this calculation.
* The cached and barrel implementations lack matching timing and workload
  evidence. Their rows have no performance values. Cache-event models,
  alternate register-file estimates and hypothetical stage counts do not
  supply measurements for those rows.

### Compare each change with its baseline

The [37 paired rows](chapter19/comparisons.csv) use the exact
revisions in the Sources table. For the issue and recovery controls,
compare `unified`, `early` and `combined` at #61 with `specu` at #58.
Compare `balanced` at #63 with `combined` at #61. At #59 use `pair32`
to isolate width and `quad32` to study window size. Use `quad32`
at #59 for the equally wide, equally sized window in `deep` at #60.
The eighth and ninth rows pair `deep` with `retimed` and `issue1` with `staged`.

The next twelve pairs compare neighboring trials and both selected
variants against their respective controls. The first nine feed the
earlier percentage table. The feedback section uses `trials.tex` for
absolute values before and after each change. Pair 22 compares D7
with the one-hart SMT control on the same instruction stream.
Pairs 23 to 25 compare F1 with D7, F2 with D7 and F2 with F1.
Pair 26 compares D7 index with D7. Pairs 27 to 29 compare Stream and
Sustained with D7, then Sustained with Stream. Pairs 30 to 37 compare BTB placement, stack
policy and early fetch with their controls. All use the original
22 images. The directed controls have separate tables.

These designs passed the 40 architectural comparisons against Spike
at each memory latency, their directed tests and the 22-image retirement
checks described above. The recovery change additionally reproduced
all counters and digests in both runs. The timing replay reuses these
verified runs. It changes no pipeline state or hardware parameters.

Each percent column is 100 times the ratio of variant to baseline
minus 100. Rate uses geometric mean IPC times internal MHz. For
`total_speedup`, divide the baseline sum of times by the variant sum.
For `quad32` to `deep` the estimated mean rate rises 61.25% and
estimated suite time falls 38.17% (1.6175× speedup).
The two statistics give different weights to the long images.

### Replay the 666.667 ps experiments

The [scalar change record](https://github.com/Ypologist/KryptoNyte/blob/c36d2608a6cdc7d20af6009355d47234ccfa4959/physical_design/asap7/CYCLE.md)
and [DeepNyte change record](https://github.com/Ypologist/KryptoNyte/blob/cf96c53c486a8f6eac3fd42c0d21c43dc986346a/physical_design/asap7/DRAIN.md)
give the hypotheses, precise Chisel changes, counter definitions, diagrams,
critical cells, stage budgets and reproduction commands for each revision.
The [teaching section](04_19_4g_cycle.tex) follows the two feedback loops.
The original Staged 1 and Retimed rows remain controls.
Each row below gives the precise elaboration commit, including rejected
versions. Compare each row with its predecessor in the same family.
The unnumbered `cycle` and `drain` keys are the final source choices.

| Trial | Key | Chisel revision | What changed |
|---|---|---|---|
| S1 | `cycle1` | [c302dc54a5e42489e75b22b505d3e2fc1b1d1ed5](https://github.com/Ypologist/KryptoNyte/commit/c302dc54a5e42489e75b22b505d3e2fc1b1d1ed5) | Delay bypass and redirection until memory |
| S2 | `cycle2` | [a0d629374bbb3733821a24b580bda990bdb2b717](https://github.com/Ypologist/KryptoNyte/commit/a0d629374bbb3733821a24b580bda990bdb2b717) | Separate byte candidates from carry selection |
| S3 | `cycle` | [02078bd04dd127c7e7a650a36075aaae24d1ca06](https://github.com/Ypologist/KryptoNyte/commit/02078bd04dd127c7e7a650a36075aaae24d1ca06) | Restore EX2 feedback and test the guard bit |
| D1 | `drain1` | [dadf1b3e630bd9aa5847f9b0e6a8caae52f7ecb4](https://github.com/Ypologist/KryptoNyte/commit/dadf1b3e630bd9aa5847f9b0e6a8caae52f7ecb4) | Separate cleanup and split execution |
| D2 | `drain2` | [7f6034f455d97acdf4eacc44b45653f487546350](https://github.com/Ypologist/KryptoNyte/commit/7f6034f455d97acdf4eacc44b45653f487546350) | Plan a retirement prefix and register readiness |
| D3 | `drain3` | [427f3aa4f33d7edb68eae62e578ecb54a3d08e4a](https://github.com/Ypologist/KryptoNyte/commit/427f3aa4f33d7edb68eae62e578ecb54a3d08e4a) | Use circular priority and announce fixed-latency results |
| D4 | `drain4` | [f1443d882fd20401eacfc4aebec93ce2621ec772](https://github.com/Ypologist/KryptoNyte/commit/f1443d882fd20401eacfc4aebec93ce2621ec772) | Factor target arithmetic and defer credits |
| D5 | `drain5` | [7912c983ac4da60d358908e67eab26ca48c31d93](https://github.com/Ypologist/KryptoNyte/commit/7912c983ac4da60d358908e67eab26ca48c31d93) | Index the rotated counter array |
| D6 | `drain6` | [7aea8786945cd7f4be7ac4f95a74a2cbc6702fb9](https://github.com/Ypologist/KryptoNyte/commit/7aea8786945cd7f4be7ac4f95a74a2cbc6702fb9) | Register the exact next stall condition |
| D7 | `drain` | [c061ff3cc19930b46436ae3a0be64a81de33fd58](https://github.com/Ypologist/KryptoNyte/commit/c061ff3cc19930b46436ae3a0be64a81de33fd58) | Preclassify fault-free branches in the head read |

The first attempt at D3 could not elaborate the circular priority
mask. See [the failed patch](https://github.com/Ypologist/KryptoNyte/commit/b10d40bfe3d4b66e4057fcd3f29cee8d381ae587).
It has no IPC, timing or area row. D3 uses the explicit mask width.
The additional S3 guard-bit tests are on the same hardware as
[the bypass change](https://github.com/Ypologist/KryptoNyte/commit/b03a56a814d1d0845bf5102fe91cbd4104cd3b0f).
Use clean output directories to exclude an unused ALU file from S1.
The scalar record retains the diagnostic results from the extra input.
Even an uninstantiated source file can change mapping order.

The ten working builds passed 40 architecture cases at both settings,
including all 84,054 retirements per setting. Two fence cases have
identical loaded bytes. For S1, S2, D1 and D2 the 40+40 runs used saved
Verilator executables with the reference ELFs from the later full gates.
Each revision also passed the 22-image retirement checks. D4 through
D7 match on every recorded workload counter and digest. D3 through D7
ran four directed programs twice, including delayed port completion,
partial retirement, tag reuse and recovery. For the trace in the text
use `rtl/DeepNyte/rv32i/target/drain/speculation.6.exec` and the adjacent
`.trace` file. These are bounded checks for RV32I.

For each trial set `id` as above and follow the linked reproduction
commands in its own checkout. Keep the original 21 mappings and set
`ALL` to the parent of `MAPPED` with `MAPPED="$ALL/mapped"` and generated
RTL in `"$ALL/rtl/$id"`. Set `TOOLS="$K/physical_design/asap7"` where
`K` is the #68 reporting revision. The full gates for the final designs
and the commands for verifying the combined report are shown below.

~~~bash
# Run each pair in its own checkout, with the same reference study.
tests/sim/check_issue.sh cycle
JOBS=6 python3 tests/sim/issue_study/cycle.py
tests/sim/check_window.sh drain
JOBS=6 python3 tests/sim/issue_study/window.py drain
# Use the mapped directories and measurement JSON from the ten checkouts.
export ASAP7_OUT="$MAPPED" CYCLE="$ALL/rtl/cycle" DRAIN="$ALL/rtl/drain"
export TRIALS="$ALL/rtl"
"$TOOLS/study.sh" check
python3 "$TOOLS/report.py" "$MAPPED" "$ASAP7_LIB" --lef "$LEF" \
  --study "$STUDY" --balanced --retimed --staged --cycle --drain --trials
for id in drain5 drain6 drain; do cmp "$STUDY/drain4.json" "$STUDY/$id.json"; done
~~~

The original study variables through `RETIMED` and `STAGED` must point
at the historical inputs. Do not regenerate an old row from a later
copy of shared Scala. Keep the native picosecond units. The command
`python3 "$TOOLS/budget.py" "$MAPPED/$id" "$WORK/stages/$id"` times
all register launches into each disjoint capture group and verifies
the unrestricted register report. Use a fresh destination. S3 and D7
both fit 666.667 ps at the mapped register boundary. The pending-count
output is 0.1010 ps slower on D7. Neither result includes routed
parasitics, clock distribution or external memory delay.

### Replay the precise exception examples

Teaching revision v1.8.1 adds a [retirement trace](04_19_4g_cycle.tex)
to the v1.8.0 data. Section `sec:rob` in [Chapter 16](04_16_Performance_Optimized_Organization.tex)
gives the history. Use fresh copies of the public sources. Set `K` to a
KryptoNyte repository containing both trial commits.

~~~bash
set -eo pipefail
scratch=$(mktemp -d)
mkdir "$scratch/s3" "$scratch/d7"
git -C "$K" archive 02078bd04dd127c7e7a650a36075aaae24d1ca06 \
  rtl/DuoIssueNyte/rv32i textbook/rv32i/src | tar xf - -C "$scratch/s3"
git -C "$K" archive c061ff3cc19930b46436ae3a0be64a81de33fd58 \
  rtl/{DuoIssueNyte,SpecuNyte,DeepNyte}/rv32i textbook/rv32i/src | tar xf - -C "$scratch/d7"
(cd "$scratch/s3/rtl/DuoIssueNyte/rv32i" &&
  sbt 'testOnly scabook.riscv.SuperscalarSpec -- -z "partitioned scalar"' \
      'testOnly scabook.riscv.CycleSpec')
(cd "$scratch/d7/rtl/DeepNyte/rv32i" && sbt 'testOnly scabook.riscv.DrainSpec')
~~~

The tests check the architectural outcome. For the printed cycle numbers,
sample the following signals in the scratch **test** files before the
indicated clock steps and repeat the sbt commands. Both loops count from
zero after reset. Count transfers only on `valid && ready`. Only a
successful store changes the model's memory.

**S3.** In [SuperscalarSpec](https://github.com/Ypologist/KryptoNyte/blob/02078bd04dd127c7e7a650a36075aaae24d1ca06/rtl/DuoIssueNyte/rv32i/src/test/scala/scabook/riscv/SuperscalarSpec.scala#L73-L100)
insert this after `if (pcs.nonEmpty) groups += pcs` and before `clock.step()`.

~~~scala
if (memError && faultIndex == 3)
  println(s"S3 c=$cycles issued=${value(io.issued)} retire=$pcs req=$req ready=${high(io.mem.ready)} error=${high(io.mem.error)} addr=${bits._1}")
~~~

The store issues in cycle 7. Follow the valid bits `xv`, `yv` and `mv`
in [RiscvCycle](https://github.com/Ypologist/KryptoNyte/blob/02078bd04dd127c7e7a650a36075aaae24d1ca06/rtl/DuoIssueNyte/rv32i/src/main/scala/scabook/riscv/RiscvCycle.scala#L29-L93)
to place it in EX1, EX2 and MEM in cycles 8, 9 and 10. The stage names
follow from these transitions. The interface log shows the three
retirement indices 0, 1 and 2 in cycles 4, 6 and 8. The assertion
`groups.flatten.toSeq == (0 until faultIndex).filterNot(skipped)`
requires exactly the ordered, correct-path prefix, including instructions
that write no register. The address stays 20 through cycles 10–13.
Only cycle 13 has a completed response. The separate misaligned
`sw x1,2(x0)` case uses the [EX2 check](https://github.com/Ypologist/KryptoNyte/blob/02078bd04dd127c7e7a650a36075aaae24d1ca06/rtl/DuoIssueNyte/rv32i/src/main/scala/scabook/riscv/SlicedExecute.scala#L92-L103)
with `byteWindow=false`. It reports cause 6 and address 2. The taken
`beq` case skips both a store and an injected fetch error.

**D7.** [DrainSpec](https://github.com/Ypologist/KryptoNyte/blob/c061ff3cc19930b46436ae3a0be64a81de33fd58/rtl/DeepNyte/rv32i/src/test/scala/scabook/riscv/DeepSpec.scala#L8)
runs [WindowChecks](https://github.com/Ypologist/KryptoNyte/blob/c061ff3cc19930b46436ae3a0be64a81de33fd58/rtl/SpecuNyte/rv32i/src/test/scala/scabook/riscv/SpeculationSpec.scala#L143-L225).
In its `run` loop, just before `dut.clock.step()` followed by
`if (redirect)`, log the two cases below.

~~~scala
if (config.drain && (errorAt == 1 || (errorAt == 0 && requestDelay == 9))) {
  val retired = io.retire.filter(r => high(r.valid)).map(r => index(value(r.pc)))
  val issued = (0 until width).filter(i => (value(e.issueMask) & (1 << i)) != 0)
    .map(i => index(value(e.issuePc(i))))
  println(s"D7 case=$faultAt c=$cycle issue=$issued retire=$retired req=$req accepted=$accepted error=${high(io.mem.error)} addr=${bits._1} redirect=$redirect")
}
~~~

In `split` (case 2) the store responses occur in cycles 22 and 30.
The two requests have byte mask 15 and addresses 0 and 4. Only the first
writes 7. The second reports cause 7 and `tval=4`. The [head checks](https://github.com/Ypologist/KryptoNyte/blob/c061ff3cc19930b46436ae3a0be64a81de33fd58/rtl/SpecuNyte/rv32i/src/main/scala/scabook/riscv/RiscvSpeculative.scala#L263-L280)
require every older live lane to retire before or with a lane that
requests memory, retires or faults. In `partialFault` (case 1) the
load and its younger branch issue together in cycle 6. The older
`addi` retires in cycle 12. The load fails in cycle 21. The
younger branch never redirects and the younger store never issues a
memory request. These are directed tests of the RV32I halt-and-report
interface, separate from the DSP multiplier comparisons.

### Check the two retimed datapaths

Use the #65 checkout for DeepNyte and the #66 checkout for the staged
scalar. Both build on #63. The independent multiplier change in #64 is
absent from both. The new experiments keep the original binary inputs,
including the two archived `-O1` images and the rebuilt Embench programs.
They use the existing RV32I scratchpad contract and software multiply.
The default generators continue to produce the original datapaths.

Prepare each checkout with the same `BOOK` and existing `tests/sim/build/study`
inputs, SHA-256 manifest, `measurements.json` and `deep.json`. Follow
[the retiming recipe](https://github.com/Ypologist/KryptoNyte/blob/e6542a7dfaba0f5498972655e71dca83a0503f52/physical_design/asap7/RETIMING.md).
Use separate scratch for new maps. The recorded runs used these commands.

```sh
# Run from #65
tests/sim/check_window.sh retimed
JOBS=6 python3 tests/sim/issue_study/window.py retimed
cmp tests/sim/build/study/{deep,retimed}.json
# Run from #66
tests/sim/check_issue.sh staged
JOBS=5 python3 tests/sim/issue_study/staged.py
```

Each core passed 40 Spike retirement and signature comparisons, then
all 40 again with waits ranging from zero through six cycles. Each set
contains 39 distinct flat binaries. The I and hints entries for
`fence-01.S` have identical loadable bytes. The staged
scalar also ran two directed ELF programs under both policies. The deep
variant ran four. Each of the two sets of 22 benchmarks reproduced every
counter and retirement stream digest of its own baseline. Copy `retimed.json`
and `staged.json` into the shared study directory. Keep the two report
directories `retimed` and `staged` alongside the original 19 for collection.
The new mappings were repeated. Their netlist hashes and setup reports
matched. `timing.csv` gives both limits and the exact logical endpoints.
No placement or routing frequency enters this comparison.

The trace in the chapter comes from
`rtl/DeepNyte/rv32i/target/retimed/speculation.6.exec` and its `.trace`
counterpart. The first store waits in cycles 19–24 and commits in cycle
25. The load commits in cycle 26 with the forwarding flag and no port
transfer. Sum `robFull`, `contention` and `cycles` separately over
`retimed.json`. Divide the first two sums by 420,067,081 for 39.00% and
15.81%. The 150,535,690 empty recovery cycles divided by 15,053,569
completed recoveries give ten cycles per redirect. These measures overlap.

The next script runs after creating `K`, `MAPPED` and `WORK` below.
Run from the book root. For each group it selects the register names
before the first underscore or bracket and times all register launches
to those capture cells. The full register path must still match.

```sh
export pd="$K/physical_design/asap7" ASAP7_LIB
here="$PWD/Latex/chapter19"
for core in issue1 staged deep retimed
do
  export design="$MAPPED/$core"
  (
    mkdir "$WORK/$core-captures"
    cd "$WORK/$core-captures"
    sta -threads 2 -no_init -exit "$here/retiming.tcl" > sta.log 2>&1
    grep 'Stage budgets complete' sta.log
    cmp r2r.rpt "$design/r2r.rpt"
    awk '/slack \(/{printf "%s %.4f ps\n", FILENAME, 1000-$1}' *.rpt
  )
done
```

The paired capture groups are listed in [retiming.tcl](chapter19/retiming.tcl).
The original `queue` and later `queues` names identify the same 4,608
storage bits. The file group excludes the scoreboard. The combined
writeback endpoint group also includes the scoreboard and completion
state, which explains why the file-only period is shorter.

### Check the proposed one-step repair

Use a second KryptoNyte checkout (`FIX`) at the #64 source commit
listed above. Run `sbt test` and `sbt 'runMain generators.GenerateRiscvCores'`
in its `textbook/rv32i` directory. The final review commit
[`c915167b41ba`](https://github.com/Ypologist/KryptoNyte/tree/c915167b41bafe8353e1a0c8673c0e28e62721ae/textbook/rv32i)
adds signed and low-word wrap checks with identical processor sources.
The book snapshot stays at its released version. Any future refresh must
be reviewed against a tagged release. When refreshing, pass
`enablePipelinedMul = false` explicitly for the one-step benchmark
and conformance cases. Do not infer hardware from the benchmark title.

A temporary integration build used the book's conformance driver with
the repaired source and both forwarding settings. Spike 1.1.1-dev
provided the references for MUL, MULH, MULHSU and MULHU. The four
signatures contain 616, 616, 680 and 754 words. The 38 RV32I and four
multiply signatures and the sequence of retired PCs and instructions
also matched in Verilator with forwarding. The public tests came from
riscv-arch-test `9bceaf5c02fa1131625bc6228b834e9e884c5801`. Compile
with `-mno-relax` to avoid compressed alignment padding. Reassembly
changed trailing padding in 33 binaries. Both sets passed. This
coverage excludes the separate privileged trap tests.

### Recreate the portable record

First reproduce the experiments above with the documented revisions,
toolchain and library. Use these absolute paths without spaces. `K` is
a KryptoNyte checkout at `d24730626f61327635bdbbe1ccb16a15d9a96756`.
`STUDY` contains the 22-image manifest, binaries, `measurements.json`
and the ReorderNyte and speculative JSON files through `balanced.json`,
plus `retimed.json`, `staged.json` and the ten feedback trial JSONs.
`MAPPED` contains the 31 matching ASAP7 report directories from
`study.sh`, the verified `simul1` directory from the SMT experiment,
`fusion` and `fusion2` from #71, `indexed` from #72, and `stream` and `sustained`
from #73. Add the five target and recovery mappings from #74 to #76
and the two from #77 and #79, 44 in total. Keep the six checked SMT files, five call data
files, five indexed-load data files, retirement, target, repair, D7 audit and product evidence under
`Latex/chapter19`.
Set `ASAP7_LIB` to the verified TT Liberty file and `LEF`
to `asap7sc7p5t_28_R_1x_220121a.lef`. Set `WORK` to a new empty scratch
directory. Keep the original runs and generated files separate.

Run from the book root. The elaboration used sbt 1.12.9, Scala 2.13.18
and Chisel 7.15.0. The extra launcher creates the split multiplier
without forwarding using the same Chisel source and lowering options.

```sh
set -eu
here="$PWD/Latex/chapter19"
pd="$K/physical_design/asap7"
git archive ad48cd62b7adff2a2185a7b9680f6869a533d060 RTL/Chisel | tar -x -C "$WORK"
project="$WORK/RTL/Chisel"
cp "$here/GenerateNoForward.scala" "$project/generators/"
(
  cd "$project"
  sbt 'runMain generators.GenerateRiscvCores' 'runMain generators.GenerateNoForward' \
      'testOnly scabook.riscv.RiscvBenchmarkSpec -- -z "Zmmul"'
)
fixed="$FIX/textbook/rv32i/synth"
python3 -B "$here/replay_scalars.py" --synth "$project/synth" --repaired-synth "$fixed" --code "$K" \
  --study "$STUDY" --images "$project/src/test/resources/benchmark" \
  --out "$WORK/scalars" --jobs 6
```

The replay adapts the public Verilator Gshare driver in scratch. A
fetch/execute model has no stall or flush pins, so the passive cache
monitor sees every fetch. Cycle budget expiry returns 124 to distinguish
the known failure from a crash. All runs check the binary SHA-256 before
simulation. Map the seven scalar hardware-multiply designs with the same scripts
and constraints as the RV32I set. Keep the product paths from the
[D7 instructions](#hardware-multiply-and-compound-issue) in scope.
Here set the absolute paths `SHARED_MAP` to the mapped d7mul folder,
`LOCAL` to the three trial directories' parent, `FLOW` to the Flow
trial directory and `PAIR` to the Pair trial directory.

```sh
export ASAP7_LIB ASAP7_OUT="$WORK/zmap"
for pair in zfe:unpipelined znofwd:pipelined_pipemul_nofwd \
            zmul:pipelined zpipe:pipelined_pipemul \
            zbtfn:pipelined_pipemul_btfn zgshare:pipelined_pipemul_gshare
do
  name=$(printf '%s' "$pair" | cut -d: -f1)
  suffix=$(printf '%s' "$pair" | cut -d: -f2)
  top=RiscvPipelined
  if test "$name" = zfe
  then
    top=RiscvFetchExecute
  fi
  "$pd/map.sh" "$name" "$top" "$project/synth/zmmul_$suffix"
  "$pd/sta.sh" "$ASAP7_OUT/$name"
done
"$pd/map.sh" zmulfix RiscvPipelined "$fixed/zmmul_pipelined"
"$pd/sta.sh" "$ASAP7_OUT/zmulfix"
ln -s "$SHARED_MAP" "$ASAP7_OUT/d7mul"
ln -s "$LOCAL/1/mapped/mul4" "$ASAP7_OUT/mul4a"
ln -s "$LOCAL/2/mapped/mul4" "$ASAP7_OUT/mul4b"
ln -s "$LOCAL/3/mapped/mul4" "$ASAP7_OUT/mul4"
ln -s "$FLOW/mapped/mulflow" "$ASAP7_OUT/mulflow"
ln -s "$PAIR/mapped/muladd" "$ASAP7_OUT/muladd"
python3 -B "$here/collect.py" --code "$K" --study "$STUDY" \
  --scalars "$WORK/scalars" --mapped "$MAPPED" --zmap "$ASAP7_OUT" \
  --liberty "$ASAP7_LIB" --lef "$LEF" --out "$WORK/records.json"
cmp "$WORK/records.json" "$here/records.json"
```

The collector verifies port constraints, timing units, mapped netlist
hashes, cell areas and path classes. It checks the scalar elaborations
against their simulated RTL fingerprints, and the 31 earlier RV32I mappings
against the public revision manifest. It checks the wrapper against
the SMT fingerprint and both call designs against their RTL and netlist
hashes. All three must match the cycles of D7 for each suite image.
The seven scalar hardware-multiply netlists and their setup and hold reports
also reproduced on a second mapping.
We separately replayed OpenSTA on the D7, F1 and F2 netlists. Both
setup reports and the hold report matched byte for byte for each of
the three cores. All five call CSVs also matched after regeneration.
We repeated static timing analysis on the 25 original mapped netlists
in fresh directories with the same OpenSTA script. Both setup reports
and the hold reports matched the originals byte for byte. To repeat
this analysis without remapping, use a new empty `REPLAY` directory.

```sh
for src in "$MAPPED"/* "$ASAP7_OUT"/*
do
  test -f "$src/netlist.sha256" || continue
  dst="$REPLAY/$(basename "$src")"
  mkdir "$dst"
  for input in netlist.v names.v dff.il top map.log netlist.sha256 rtl.sha256
  do
    cp "$src/$input" "$dst/"
  done
  "$pd/sta.sh" "$dst"
  for report in r2r overall hold
  do
    cmp "$src/$report.rpt" "$dst/$report.rpt"
  done
done
python3 -B "$here/collect.py" --code "$K" --study "$STUDY" \
  --scalars "$WORK/scalars" --mapped "$REPLAY" --zmap "$REPLAY" \
  --liberty "$ASAP7_LIB" --lef "$LEF" --out "$REPLAY/records.json"
cmp "$REPLAY/records.json" "$here/records.json"
```

### Reproduce the stage budgets

Teaching revision v1.6.1 adds the [pipeline balancing method](04_19_4c_asap7.tex)
before the [recovery example](04_19_4d_balance.tex). The v1.6.0 data,
workloads and timing boundary are unchanged. To reproduce the table,
reuse the replay above with the same `K`, `ASAP7_LIB`, `REPLAY` and
`WORK`. Use fresh output directories. Each query restricts the
launch and capture registers on the same mapped netlist. The selectors
match the part of a logical name preceding its first underscore or
array index, so `a` selects both operand lanes and excludes `atWb`.

```sh
set -eu
export pd="$K/physical_design/asap7" ASAP7_LIB
cat > "$WORK/budgets.tcl" <<'TCL'
read_liberty $::env(ASAP7_LIB)
read_verilog netlist.v
link_design [string trim [exec cat top]]
read_sdc $::env(pd)/core.sdc
proc cells_for {args} {
    return [get_cells [exec python3 -c {
import json, re, sys
names = json.load(open("registers.json"))
print(*(cell for cell, q in names.items() if re.split(r"[_\[]", q)[0] in sys.argv[1:]))
    } {*}$args]]
}
set any [all_registers]
set ex {x a b executing}
if {$::env(build) eq "balanced"} {
    lappend ex prefixes badDirect indirect decodedFault
    report_checks -from $any -to [cells_for prefixes] -path_delay max -digits 4 > masks.rpt
}
foreach {name capture} {read {read reading} operands {a b} valid executing
                        writeback {results atWb wbValid}} {
    report_checks -from $any -to [cells_for {*}$capture] -path_delay max -digits 4 > $name.rpt
}
foreach {name launch} [list execute $ex head head] {
    report_checks -from [cells_for {*}$launch] -to [cells_for prf] -path_delay max -digits 4 > $name.rpt
}
TCL
for build in combined balanced
do
  export build
  (
    mkdir "$WORK/$build-budgets"
    cd "$WORK/$build-budgets"
    for f in netlist.v netlist.sha256 top registers.json r2r.rpt
    do
      cp "$REPLAY/$build/$f" .
    done
    sha256sum -c netlist.sha256
    sta -threads 2 -no_init -exit "$WORK/budgets.tcl"
    groups="read operands valid writeback execute head r2r"
    if [ "$build" = balanced ]; then groups="$groups masks"; fi
    for name in $groups
    do
      grep -H ' slack (' "$name.rpt"
    done
  )
done
```

Subtract each reported slack from 1,000 ps. The mask group exists
only in `balanced`. The `execute.rpt` and `head.rpt` periods change
from 3,116.0417 and 1,849.2709 ps to 1,705.0914 and 1,775.0016 ps.
Check both against the unrestricted `r2r.rpt`. The largest path in
a subset need not limit the clock.

### Add a design

1. Keep [the comparison](04_19_5_cumulative.tex) after all Chapter 19
   problems. Add a stable ID and the configuration to `processors.csv`.
   Record the exact source revision and commands here.
2. Use the same inputs, reference, stop rule and timing boundary. For a
   new window core supply `<id>.json` and the matching mapped directory.
   Extend the verified RTL manifest in the corresponding source revision.
   Other interfaces may need a replay adapter. For a new input set or
   flow, use a separate comparison. Use `unmeasured` with an empty suite
   while the evidence is incomplete.
3. For an optimization, add the two IDs to `PAIRS` in `summary.py`.
   Check the relevant correctness gates and document exactly what the
   variant changes. Keep physical pilots separate from this table.
4. Recollect and review `records.json`. Run `python3 -B Latex/chapter19/summary.py`
   to refresh all CSV and TeX outputs. Run the checks above, rebuild the
   book and inspect the last pages. Keep the RV32I table last.

## Checksums

These SHA-256 digests identify the exact flat inputs and the local
machine-readable results. A change in JSON serialization can change a
file digest without changing any measurement.

| Input or result | SHA-256 |
|---|---|
| `dhrystone.bin` | `064c38a4746f9211e37425c78f24fd01464df5f02a34956c9eb043c3942280d3` |
| `coremark.bin` | `2a55c57c1fdc20219f274cf79a39f0fe858445defff2d3e8bc5d39ec7e5cd89b` |
| `rv32i_bench.bin` | `3d11ce607173367ab161ef3cd77eedecf33e65dca1fd8790adffb96a2172d467` |
| `aha-mont64.bin` | `a2ee34e4f43f6fcaf1b27c8c9f444459eb775c9b54f9510e4d5fe2d049cb8c8f` |
| `crc32.bin` | `43738008a16016fd2ea541efb70c2e4fde61306af30b38b8beae0101a2e316e1` |
| `cubic.bin` | `2cdbd6f77733526a92a9b4d5c3a0479ceecdec70b9adf1863e4bf4b10219f5a8` |
| `edn.bin` | `9a1b8c343a7b52ee10c19ffc3d7fbfe2e9980413a3aaa880af377fefab8d459b` |
| `huffbench.bin` | `dfdb530c5a19293d0e3ba64ee67adea30c59ad2d20174b2f21227beff72f11f0` |
| `matmult-int.bin` | `96fba6f9dd87a78388345ba105ee538dd2486ea9d944496ddc485dbb0a070269` |
| `minver.bin` | `7e38b8f3097c3911da6a65e520d166b60bcafc455d7368c0a087eb09f6977b91` |
| `nbody.bin` | `a56e99b030f41d390078d5a77ad5439e8feab4c957df69286675124cf6f5f650` |
| `nettle-aes.bin` | `b84d70145f4cef1177b4fddc79a9716a03fad97ea018f120c29f6e46c6ce967c` |
| `nettle-sha256.bin` | `782c4ef091d012d55cc024c1a36bd0b410ba474d431ded3cec45e00b0bb62995` |
| `nsichneu.bin` | `958ed33d15a174643236878ffbf7c29a6c83126b4e9073bcc8e38a0b2421c13d` |
| `picojpeg.bin` | `ffbc678cb78555ede4fa62b5020071671c5e714d5b0d7fed208c3fea0d1d9438` |
| `qrduino.bin` | `5fbcbdbec47d95d4f12424c3e621a4a589cb8317bedd2152ee02dd4405097c4e` |
| `sglib-combined.bin` | `f690f51598ef0964daad195ea42dd118fdcc64e04d3b37b2f1fad4fdf1cc2d09` |
| `slre.bin` | `1bdf3b24e8bd67e27904ee9b72fd7556d270a1e5c83364587b47cf811601b69c` |
| `st.bin` | `b88a3fb19a27db3db702920f9767b9ba2191dde2b5983c11f323781e7a5120ad` |
| `statemate.bin` | `79d5b4652f45ea72c575324bdf67e06e3ff499561afda26fe4250a95ca031782` |
| `ud.bin` | `f1031a017b670d8a8ec10b7c1917eb06c1543511644af00a6cd46106ea4ac41f` |
| `wikisort.bin` | `eef388efce89b27913b7fae483f67de8d084a06f0065a4b0867573665d01ff01` |
| `manifest.json` | `ec4b8f13f113c8173a42a4afa558bb4dd6915b3fa2ef60179cbcaf2e7b6ba583` |
| `measurements.json` | `c683be0ec8e29f1105bbee267a5074134fb309ab9d6edccb1b4570e84613f533` |
| `reorder.json` | `88e3b149f3d333e7a5c6809f0242a4132acecdf581cfb1c61923348748941e45` |
| `gshare.json` | `605f4f8510cd5f50ce81b9aa247bbc2eb035fbc4f16f0c05f20f0b3198fd85f3` |

## Window run checksums

| Result | SHA-256 |
|---|---|
| `specu.json` | `ba6c3d19031eb58e1b5224a6f46af2943647ab81ce2eb7f4c32e39a0ff1babe2` |
| `pair32.json` | `6c54936a0d8c60e66dea684ab46a3091a2541035f34b5676480fdee241856e59` |
| `quad32.json` | `c3ac09b5ed6864dceeca080e96f6bcba629f2d90c4ce84e00d1913d1983f4d43` |
| `quad64.json` | `48b4f521c8b59da11d5b2ab651355295759d570d4df80df3b8767249ff2063e3` |
| `deep.json` | `629273aa6d5682dfe2e73fb2d7acd1a6deb25e78b714833f85ac487f09d0534a` |
| `unified.json` | `c5c16a660928d081888a1c9317ae21ac68e2eb7e16d5e89a088bb9ebea8f40aa` |
| `early.json` | `1c560defe8ee1d0cc63e95d4b3dc6b662045307415489f4eb665cd7dc848c7a5` |
| `combined.json` | `77229f9098993c2d8cc1a4fdc53fba05915ed555d87df444d24ae1c6214b78ad` |

## Feedback trial checksums

| Result | SHA-256 |
|---|---|
| `cycle1.json` | `3c65dbd41a318623fc193612473c8268349ee6bed63587f05c65b639132ef8d7` |
| `cycle2.json` | `8954a721a00f2c2404b8c4d35db199a529d27dbecaeeeaa0b1e5471bc0e55657` |
| `cycle.json` | `22729c0865e5d5f36596e6ef2352e4acb67f9dc903c32fa540887751ac3972b3` |
| `drain1.json` | `fc680f3f3e1818f3b916bd06e195615028330694006d6c492fcd61ab6bca5f22` |
| `drain2.json` | `7e99dfb8d0391c93e10bcb0570061e42a26f3c0487bbd5c9c06e7d2416a1a325` |
| `drain3.json` | `dc1ad0633468e1f538bce4eaddf143fc50b32809b27c9208445d208c51acb55c` |
| `drain4.json` | `9aa6d48f49c75931e7ecc90fd6494dc281df460951705fa7568b0c789f40f8c1` |
| `drain5.json` | `9aa6d48f49c75931e7ecc90fd6494dc281df460951705fa7568b0c789f40f8c1` |
| `drain6.json` | `9aa6d48f49c75931e7ecc90fd6494dc281df460951705fa7568b0c789f40f8c1` |
| `drain.json` | `9aa6d48f49c75931e7ecc90fd6494dc281df460951705fa7568b0c789f40f8c1` |
