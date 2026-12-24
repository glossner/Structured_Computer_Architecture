# Replaying the D7 compiler and instruction-level parallelism study

This supplement accompanies [Chapter 19](../../04_19_4k_ilp.tex), revision 1.12.0.
The unchanged [processor comparison](../summary.csv) uses the original 22
images. Only 21 have reproducible source builds. The `o1` label on
`rv32i_bench` means membership in the original set. Its compiler options
are unknown. The 356-byte code image is the combined software-multiply FIR
and dot product. No alternate DSP image enters the paired study.

## Recompute the tables without a simulator

Run in this directory with Python 3.11 or newer, with assertions enabled.

```sh
python3 tables.py --check
```

[observations.csv](observations.csv) holds integer counts and SHA-256
digests for 22 original, 21 O3 and 21 U runs. [programs.csv](programs.csv)
reports rates, dispatch and retirement diagnostics, dependence results
and time by program. [totals.csv](totals.csv) has separate original and
matched cohorts. Use `python3 tables.py` to regenerate the latter two
files and the four LaTeX table bodies. [scalar.csv](scalar.csv) records
the earlier in-order controls in [execution.csv](../execution.csv).
[sanity.csv](sanity.csv) records the independent ADDI streams.

The weighted rate is the sum of retired counts divided by the sum of
cycles. The GM gives every program one vote. Speedup is reference cycles
divided by candidate cycles for the same inputs. The paired reference is
O1 except in the last column of the unrolling table, which divides O3 by U.
Time in milliseconds is cycles times 656.5394 divided by a billion. This
is the existing D7 mapped register-to-register setup estimate from
[summary.csv](../summary.csv), with an ideal 1,000 ps clock, ASAP7 RVT TT
at 0.70 V and 25 °C, and 2 fF output loads. The limiting all-path period
is 656.6404 ps. No new timing run or physical closure is implied.

## Rebuild the inputs and observe D7

Use an isolated KryptoNyte checkout. The design is
[D7 at cf96c53c486a8f6eac3fd42c0d21c43dc986346a](https://github.com/Ypologist/KryptoNyte/tree/cf96c53c486a8f6eac3fd42c0d21c43dc986346a).
The observer uses the [later simulator at a370ba8563f48f5fc7e0ff58330d4e63d11dd81c](https://github.com/Ypologist/KryptoNyte/tree/a370ba8563f48f5fc7e0ff58330d4e63d11dd81c/tests/sim)
in `drain` mode, with both fusion options disabled. These are proposed
revisions, independent of the pinned scalar release. On the original
images the observed design reproduced all 22 archived D7 cycle counts,
counter sets and retirement hashes. The SimulNyte
[one-hart controls](../smt/smt-harts.csv) match by program, image,
retirement hash and cycles. No O3 SimulNyte run is inferred.

Use the [Chapter 19 source and toolchain setup](../../CHAPTER19.md#reproduce-the-combined-run)
for `BOOK`, `ORIGINAL`, `EMBENCH` and `PICOLIBC`. Use absolute paths.
The historical bare-metal sources and linker script must be provided
separately. [inputs.csv](inputs.csv) identifies those files and the
libraries by digest. The runner checks the applicable hashes before building. Embench-IoT 1.0 uses a clean
[0466a18e4f6b47e19598d7c6ba72916d54b68f65](https://github.com/embench/embench-iot/tree/0466a18e4f6b47e19598d7c6ba72916d54b68f65)
checkout. Keep its validation functions and repeat counts. Dhrystone
uses 20 runs and CoreMark one iteration. All timings include setup,
warm-up where present, and validation through the first result store.
They are processor experiments, with no benchmark certification.

The measured environment used Clang 21.1.8 (Ubuntu 6ubuntu1), LLD and
llvm-objcopy 21.1.8, RV32I libgcc 14.2.0, Picolibc 1.8.10, Spike
1.1.1-dev, Verilator 5.032, C++17 and Python with pyelftools on
little-endian Linux. Common flags were

```text
--target=riscv32 -march=rv32i -mabi=ilp32 -ffreestanding -fno-builtin
-nostdlib -fuse-ld=lld -Wno-macro-redefined -T bench.ld
```

Embench adds `-Wno-unknown-attributes -DCPU_MHZ=1 -DWARMUP_HEAT=1`
and uses the existing startup assembly, board support, C and math
libraries and libgcc. [replay.py](replay.py) specifies the order of
objects and libraries and prints the commands. The settings were

| Build | Additional flags |
|---|---|
| Original source builds | `-O1` |
| O3 | `-O3` |
| First trial | `-O3 -funroll-loops -mllvm -unroll-threshold=300` |
| U, recorded as `runtime` | `-O3 -funroll-loops -mllvm -unroll-threshold=1000 -mllvm -unroll-partial-threshold=300 -mllvm -unroll-allow-partial -mllvm -unroll-runtime` |

The first trial matched all O3 images byte for byte and has no separate
performance row. The O1 rebuilds matched all 21 original images. Dhrystone
and CoreMark also matched their historical O3 binaries. Some linked
Embench ELFs already carry a `zicsr` library attribute at O1.
[image.py](image.py) rejects any executable word outside the RV32I subset
used here. The images contain no CSR or M-extension instructions.

Set `K` to that later checkout, `HERE` to this directory, and `W` to
a fresh writable scratch directory outside either checkout. Reserve room
for roughly 20 GB of retirement streams. The standard KryptoNyte commands
below prepare the two simulator builds. Where these already exist, begin
at `bash build.sh`. The observer depends on Verilator's generated C++
names. A version change may require adjusting those names.

```sh
export HERE="$PWD" SIM="$K/tests/sim" W
(cd "$K" && tests/sim/check_issue.sh && tests/sim/check_window.sh drain)
bash build.sh
python3 replay.py --sanity
python3 replay.py dhrystone coremark crc32 aha-mont64
python3 replay.py
```

Without names the runner checks the full cohort and overwrites its own
scratch files. `ISSUE1` optionally supplies the path to a prepared
one-wide executable. `build.sh` links a copy of the public C++ driver
to the original generated D7 objects with [probe.hpp](probe.hpp) included.
It adds no Chisel state or ports. The sample precedes the full run.
The replay compares executable hashes, Spike mailbox and retired count,
both simulator streams and counts, and every recorded model and
microarchitecture counter. Spike uses `--isa=rv32i_zicclsm` and 4 MiB
at `0x80000000` to match the immediate byte-addressable scratchpad.
The memory alignment policy here differs from the strict architectural
tests. A mailbox value of 1 indicates success, except for the DSP's
numerical result 1,809.

Each retirement hash covers seven little-endian 32-bit words in order.
They encode PC, instruction, destination, write value, effective address,
store mask and store data. Unused fields are zero.
[check.cpp](check.cpp) independently executes the subset from the flat
image and checks the trace, including enabled store bytes. This is an
input-specific reference. Spike supplies the result and count, not a
full per-instruction log. Compare traces within an optimization setting.
The 64 distinct rows cover 691,169,600 retirements.

## Reading the counts

* `s` and `d` prefix static and dynamic fields. Each direct target,
  function entry, executable section start and fall-through after a
  control transfer begins a block. In the trace a transfer always ends
  the current block. Unresolved indirect entries might be missing in
  the static partition. `bb0` through `bb5` count lengths 1, 2, 3–4,
  5–8, 9–16 and above 16. Mean length divides words by blocks. The
  instruction-weighted mean divides the sum of squared lengths (`sq`)
  by words. `alu` combines OP and OP-IMM, `upper` combines LUI and
  AUIPC, and `br` counts conditional branches. JAL and JALR are separate.
* `raw`, `war` and `waw` count instructions conflicting with any
  earlier instruction inside a block, once per kind, ignoring x0.
  The greedy consecutive bundles (`strict` and `ren`) allow one memory
  operation, stop at a block boundary and exclude all three conflicts or
  only RAW, respectively. For example, `dren4g2` counts size-two groups
  at width four after renaming. Width one always has one word per group.
* [ilp.cpp](ilp.cpp) uses last-writer register tags and actual byte
  addresses. `trueCP` is the unit-time longest path through register RAW
  and store-to-load edges. `orderedCP` also preserves overlapping
  store-store and load-store order. No register WAR or WAW edges enter
  either graph. Perfect steering removes control dependences. This can
  expose distant iterations that real hardware cannot see.
* `w4n32` gives cycles at width four and 32 entries. An instruction
  enters once there is room and a dispatch slot. It reserves the earliest
  free issue slot after every predecessor finishes. Reserving in age order
  lets younger work fill earlier holes. Retirement requires completion
  and all older retirements and is capped at the same width. Released
  entries are available at that boundary. Width one takes one cycle per
  instruction at unit latency, for every window. The finite-window
  results are schedules under ideal assumptions, without a claim of
  global optimality. [test_schedule.py](test_schedule.py) includes an
  independent cycle-by-cycle oracle and window-wrap checks.
* The four-wide, 32-entry sensitivities use a single issue port for
  memory (`onePort`), fully ordered memory (`serialMem`), or uniform
  four-cycle results (`latFour`), each starting from the ideal case.
  `headModel` instead uses four cycles to dependent issue for ALU data,
  at least six to commit, one ordered transfer at retirement ending the
  prefix, and two more cycles for a load consumer. It omits forwarding,
  prediction misses, row changes, bank limits and physical-register
  pressure. The observed grant spacings can be inspected with the
  simulator's `--execution` option.
* `front0…4` partition cycles into advance, ROB only, PRF only, both
  and redirect cleanup. `decode`, `rename` and `stage` count set bits of
  the fetch, decode and rename masks on advance. `rows` and `dispatch`
  count pushed rows and valid instructions. `robFull` and `prfFull`
  are overlapping raw events. `occupiedRows` and `pending` sum
  occupancies across cycles. `ready0…4` count eligible operations capped
  at four outside cleanup. `pending0` counts the no-pending subset.
  `issue0…4` count grants over all cycles. `blockedBank` sums capped
  eligibility minus grants. Bank placement and contention flags describe
  issue opportunities, not certain cycle savings.
* `group0…4` count all cycles by retirement width. Within `group0`,
  `idle0…5` use the first matching condition in the chapter's cycle
  table. `br0` and `br1` count redirects following Bxx and JALR.
  `types0…3` count retiring integer, load, store and control instructions.
  In this order `ageI` and `ageC` sum dispatch-to-grant and grant-to-commit
  intervals, `headWait` counts idle cycles in the last three classes by
  oldest instruction, and `ends` counts partial commits by last operation.
  `postMem` counts those live-head waits immediately after a partial
  memory retirement. `waitLoad` samples pending heads with a busy load
  source. These are overlapping diagnostics. Only the exclusive cycle
  table should be summed.

To inspect the unrolling outlier, find `__muldi3` and `benchmark_body`
with `riscv64-unknown-elf-nm -n` in each `aha-mont64/code.elf` and count
matching PCs in the corresponding `retire.raw`. At O3 the body PC
`0x800008c0` occurs 424 times. In U, `0x80001d9c` occurs 424 times.
The helper's entry count drops from 14,850 to 80. U saves 15,353,179
cycles on this one input while the full matched set saves 13,764,251.
The arithmetic uses all 21 inputs and shows the outlier's influence.
