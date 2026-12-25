# DeepNyte on the 100-iteration CoreMark input

[Chapter 19 v1.23.0](../../04_19_4t_coremark.tex) tests an architectural
IPC goal on existing processors. [The earlier one-iteration runs](../ilp/WEIGHTING.md)
and the original 22-image comparison keep their own sources, intervals
and weighting. No CoreMark score is submitted. These are RTL experiments.

## Check the published measurements

From the textbook root on a machine with Python 3.11 or newer, run

```sh
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

[coremark_tables.py](../coremark_tables.py) reads three CSVs and verifies
the joins, retirement and issue histograms, idle accounting, CRCs and
model intervals. It renders [panels.tex](panels.tex).

* [references.csv](references.csv) gives the seven performance images and
  their validation counterparts. The image hash covers the flat binary.
  Text size adds all executable section sizes, in bytes. Counts run from
  program entry through the first completion store. The two index columns
  delimit a zero-based half-open interval of retired instructions.
* [observed.csv](observed.csv) holds the corresponding seven performance
  runs, a second core on the exact C3 binary, and two validation runs.
  Each hash covers the entire raw RTL retirement stream, including setup
  and shutdown. `total` counts clocks for that entire stream. `retired`
  and `cycles` cover only the timer interval. The two validation rows
  never enter the performance comparisons. The `mulEntries`, `mulWords`
  and `mulControls` fields count the entry PC, all retired instructions,
  and branches or jumps inside the linked `__mulsi3` symbol range within
  the interval. The `products` field counts architectural multiplies.
* [schedules.csv](schedules.csv) holds **cycle counts** from the known-path
  experiments. Divide the instruction count in `roi` by the chosen
  cycle column for modeled IPC. The `p6` and `p4` counters partition
  loads in priority order by zero destination, older store, occupied
  port and early read. These eight fields count events, not clocks.
  Each schedule uses the Spike stream for its own compiler and ISA.

## Reproduce the inputs

Use a clean [KryptoNyte checkout at 7ba05d8](https://github.com/Ypologist/KryptoNyte/tree/7ba05d870f50da8f67d5b51426970c86813d23da)
and its normal sbt/Chisel, Verilator and RISCOF environment. Set `K` to
that checkout, `STUDY` to this directory, `ORIGINAL` to the original
chapter benchmark archive, and `W` to an empty external work directory.
Export all four paths. The full experiment needs several tens of GB
of scratch space. This supplement does not distribute the benchmark,
the port, firmware or retirement streams. Only the original `bench.ld`
and `coremark/riscv_baremetal/core_portme.{c,h}` are needed from the
archive. [build.py](build.py) checks them against [inputs.csv](../ilp/inputs.csv).
Without those files the CSV checks still work, but a different port can
change code layout, branches and register allocation.

Use a little-endian host with pyelftools, C++17, Verilator 5.032,
Spike 1.1.1-dev, LLVM/Clang and LLD 21.1.8, GNU readelf and bare-metal
RISC-V GCC 14.2.0. The observer includes Verilator headers from
`/usr/share/verilator/include`. Use the [official v1.02 sources](https://github.com/eembc/coremark/tree/96a71e474305e2ba177bcc5427a46f5429582bc8).
The tag passes the six supplied MD5 checks. This deliberately leaves
the chapter's historical source, including its different header, alone.

```sh
export SIM="$K/tests/sim" COREMARK="$W/official"
mkdir -p "$W"
git clone --branch v1.02 https://github.com/eembc/coremark.git "$COREMARK"
(cd "$COREMARK" && git rev-parse HEAD && md5sum -c coremark.md5)
cd "$STUDY"
keys="ci1 ci3 cz1 cz3 czu gz2 gzu"
python3 -B build.py $keys
for k in $keys; do python3 -B build.py "$k-validation"; done
```

The common options are `-mabi=ilp32 -ffreestanding -fno-builtin -nostdlib
-DITERATIONS=100 -DTOTAL_DATA_SIZE=2000`. Clang also uses
`--target=riscv32 -Wno-macro-redefined`. Both use the same port and
`ld.lld -m elf32lriscv -T bench.ld`. The scripts check the ISA string
and ABI flags in each ELF. Each port copy identifies the build, selects
either performance or validation seeds and uses the original startup
and software arithmetic. There is no LTO or hardware divide.

| Key | Label | Compiler | ISA flag | Optimization |
|---|---|---|---|---|
| ci1, ci3 | Tag C1, C3 | Clang | `-march=rv32i` | `-O1`, `-O3` |
| cz1, cz3 | Flow C1, C3 | Clang | `-march=rv32i_zmmul` | `-O1`, `-O3` |
| czu | Flow CU | Clang | `-march=rv32i_zmmul` | U below |
| gz2, gzu | Flow G2, GU | GCC | `-march=rv32i_zmmul` | `-O2`, `-O3 -funroll-loops` |
| scout | Scout C3 | Clang | `-march=rv32i` | identical `ci3` image |

Clang U uses these flags, retaining the earlier compiler trial.

```text
-O3 -funroll-loops -mllvm -unroll-threshold=1000 -mllvm -unroll-partial-threshold=300 -mllvm -unroll-allow-partial -mllvm -unroll-runtime
```

## Validate the work before using the cycles

The independent native POSIX check used GCC 15.2.0.

```sh
(cd "$COREMARK" && gcc -std=gnu11 -O2 -I. -Iposix -DITERATIONS=100 \
  -DTOTAL_DATA_SIZE=2000 -DFLAGS_STR='"-O2"' \
  core_{list_join,main,matrix,state,util}.c posix/core_portme.c -o "$W/native")
"$W/native" 0 0 0x66 100
"$W/native" 0x3415 0x3415 0x66 100
```

Both native runs explicitly fail the [minimum duration rule](https://github.com/eembc/coremark/blob/v1.02/README.md).
The bare-metal port supplies a constant elapsed tick and discards printed
text. Its completion store alone cannot establish correctness. The five
CRC arguments to `ee_printf` must agree with the native run, in the
order seed, list, matrix, state, final. Size is 666 per algorithm.

| Input | Seed | List | Matrix | State | Final |
|---|---:|---:|---:|---:|---:|
| Performance | e9f5 | e714 | 1fd7 | 8e3a | 988c |
| Validation | 18f2 | e3c1 | 0747 | 8d84 | 844d |

```sh
cd "$STUDY"
c++ -O3 -std=c++17 reference.cpp -o "$W/reference"
c++ -O3 -std=c++17 schedule.cpp -o "$W/schedule"
python3 -B check_schedule.py "$W/schedule"
for k in $keys; do python3 -B reference.py "$k" "$k-validation"; done
for core in tag mulflow scout; do (cd "$K" && bash tests/sim/check_window.sh "$core"); done
python3 -B latency.py
bash observer.sh tag mulflow scout
python3 -B experiment.py rtl $keys scout czu-validation gzu-validation
python3 -B experiment.py model $keys
python3 -B experiment.py collect
for f in observed references schedules; do cmp "$W/$f.csv" "$f.csv"; done
```

[reference.py](reference.py) uses a zero-initialized 4 MiB scratchpad
at `0x80000000` and adds `Zicclsm` to Spike's configured access policy.
[reference.cpp](reference.cpp) skips the ROM prefix verified by `minstret`
and records PC, instruction, destination, value, address, byte mask and
store data. The RTL comparison checks every architectural field, ignoring
only disabled store bytes. A missing or extra record fails. Both streams
stop at the store of 1 to `0x80040000`. No extra waits are injected into
this benchmark. The conformance gates separately run delayed responses.

The observer links the unmodified Verilated model with a copy of the
simulator driver instrumented by [meter.hpp](meter.hpp). On Spike,
`start_time` entry gives the resume PC in `ra`. The first instruction at
that PC opens the interval. `stop_time` entry is the exclusive end.
On RTL the observer decodes the direct JALs to those symbols and checks
the same two instruction indices. The last counted instruction is the
call to `stop_time`. Both timer bodies are outside. Count both boundary
clocks once, including only in-range retire slots. `split` records any
shared boundary clocks. Issue and other event counts cover these clocks,
so may include speculative work and operations from outside the interval.

## Interpret the machines and counts

See [GenerateDeep.scala](https://github.com/Ypologist/KryptoNyte/blob/7ba05d870f50da8f67d5b51426970c86813d23da/rtl/DeepNyte/rv32i/src/main/scala/scabook/riscv/GenerateDeep.scala)
and [RiscvSpeculative.scala](https://github.com/Ypologist/KryptoNyte/blob/7ba05d870f50da8f67d5b51426970c86813d23da/rtl/SpecuNyte/rv32i/src/main/scala/scabook/riscv/RiscvSpeculative.scala).
All three have eight four-slot rows and four issue lanes. Tag has a
return stack, early steering and registered producer-tag comparison.
Flow32 (`mulflow`) has four pipelined product units and different
integer wakeup and redirect controls. Changing ISA and core together
does not isolate the benefit of a multiplier. For the load experiment
only, Scout is exactly `tag.copy(probeLoads = true)`.

Each `retire0` clock goes into the **first** matching row below.
The six counts and clocks with at least one retirement partition the
interval. This is an observation of the oldest live slot, not a claim
that all cycles in a category could be recovered.

| Field | Predicate on an empty retirement edge |
|---|---|
| idle0 | After redirect until retirement resumes |
| idle1 | Old snapshot discarded |
| idle2 | No live slot in the head row |
| idle3 | Oldest slot still pending issue |
| idle4 | Issued, completion bit clear |
| idle5 | Completion bit set, awaiting retirement |

Other counters overlap. `rob` and `prf` count explicit backpressure
signals. `fullRows` counts occupancy of eight rows even on a turnover.
`pending` sums pending slots. `noPending` and `none` distinguish no
pending work from pending work with no grant. Neither implies a unique
cause. `contention` and `conflict` count issue-bank and memory-port
conflict signals. `controls` includes conditional branches, JALs and
JALRs. Redirects per thousand retirements use the redirect signal.
`fetch` counts edges without either backpressure signal or redirect,
and `fwords` sums the registered mask population there. Neither checks
parking or downstream acceptance. `memEnd` counts memory-terminated
prefixes, `partialMem` the ones shorter than four and `tail` the unused
suffix slots. An unused slot need not have a ready successor. `access`
counts valid external handshakes. A forwarded load still ends a prefix
but needs no handshake. The simulator's `forwardedTotal` covers the
whole run. A Scout preview has external valid low and is never counted
as an architectural access.

## Reproduce the constraints

[latency.py](latency.py) emits five 128-operation dependency chains.
Verilator exposes issue and retire PCs with `--execution`. The test
checks all computed values, completion store and Spike retirement count.
Minimum dependent grant intervals are 2 clocks for Tag ADDI, 4 for
Flow32 ADDI, 5 for Flow32 MUL and 8 for dependent LW on both.
Minimum grant-to-retire distances are 6 except for MUL at 8. In the
Tag pointer chain, `0x80000008` issues at 9, retires at 15 and the
dependent `0x8000000c` issues at 17.

[schedule.cpp](schedule.cpp) reads the architectural records including
setup, reconstructs every effective address and reuses the [earlier
scheduler](../ilp/ilp.cpp). All models see the correct path, remove
WAR and WAW between renamed registers, and keep true register edges.
The bounds give the first 32 in-interval operations away for free,
including their results. A younger instruction cannot already be
issued before the first timed retirement with this 32-entry ROB.
Clock zero is that first retirement. Count through the final retirement
inclusively. These are **conditional** constraints for Tag and Flow32
with head-only load release. Never apply them to Scout.

* `chain` allows unlimited resources and free nonloads. For each
  instruction let `s` be the later source-ready time. Update the
  in-order retirement frontier to the maximum of its previous value
  and `s`, adding six to `s` before taking that maximum for a load.
  A load consumer waits for the resulting frontier plus two clocks.
  Other destinations are available at `s`. Even read-read serialization
  is absent. This relaxation omits memory edges as a bound only.
* `floor` also enforces four-wide admission and retirement, 32 live
  slots, at least six clocks from grant to retirement, and measured
  producer gaps. Keep unlimited grants, with at most one architectural
  memory retirement per clock. In the drain logic `request` includes
  forwarded loads, `PopCount(request) <= 1`, and loads wake via
  `retiringLoads` even on a forwarding hit. `floorAlu2` uses the
  two-cycle integer gap on both cores. Divide by these cycle minima
  to get IPC ceilings conditional on those rules.

The following schedules instead replay from entry, subtract the first
timed retirement clock and add one. They reserve oldest first, with
four issue slots, four-wide admission and retirement and 32 in flight.
They demonstrate particular schedules, without searching for optimality.

* `unit` is the one-cycle model with unlimited memory ports. `onePort`
  limits it to one access per issue clock. `uniform4` instead gives
  all operations a four-clock latency and removes the port limit.
  All three order conflicting bytes using the known addresses.
* `head` adds per-operation timing to a perfect front end. Retirement
  takes at least six clocks from issue, eight for products. Memory
  transfers occur in order at retirement, one per edge. `headAlu2`
  changes only ordinary integer wakeup to two clocks.
* `probe6` and `probe4` keep the head transfer and all the same
  constraints except load wakeup. Once per load, try an idle-port
  private-memory read four or two clocks after grant. Only proceed
  when all older stores have retired and no older access uses the
  port on that edge. The consumer can issue two clocks later. A lost
  attempt falls back to the head. The in-order confirmation transfer
  precedes any younger mandatory transfer. These schedules do not model
  the exact Scout pipeline. They size a prospective change without
  requiring knowledge of future addresses.
* `load4` and `load2` reserve one memory issue per clock, model a store
  buffer and use the indicated access latency. Per byte, reads wait
  for the last writer and stores wait for older readers and writers.
  These early-access schedules assume exact byte addresses.
  `both4` and `both2` also grant a two-clock ALU. `fast` grants a
  one-clock ALU and two-clock memory. Products retain five clocks.
  None of these experiments costs out hardware for the assumed paths.

[Tag](../throughput/timing.csv), [Flow32](../products/flow/timing.csv)
and [Scout](../blocks/timing.csv) use existing mapped ASAP7 RVT TT,
0.70 V, 25 °C, 2 fF data. The register-to-register and all-path
periods in ps are respectively 679.4829/679.4829, 676.1512/680.6860 and
845.1636/845.1636. Multiply RTL cycles by the first period and divide
by 1,000,000,000 for estimated ms. These mapped estimates exclude
placement and wires. No clock is assigned to a model.
