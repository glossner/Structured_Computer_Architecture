# Scaling the cumulative window

Chapter 20, experiment v1.33.0. Start with [Chapter 19's measured mechanisms](../../chapter19/supply64/README.md).
The [CPU feature matrix](https://github.com/Ypologist/KryptoNyte/blob/7758a3c4e75cb6e66d2c84fa255861e4b6d05ccc/rtl/SummitNyte/rv64gc/CREST.md)
maps the RV32 changes to RV64 source and tests. See [PR 120](https://github.com/Ypologist/KryptoNyte/pull/120)
and the [entry points and gate sequence](https://github.com/Ypologist/KryptoNyte/blob/7758a3c4e75cb6e66d2c84fa255861e4b6d05ccc/tests/sim/summit/CREST.md).
The historical teaching-release pin stays unchanged.

## Revisions and comparisons

| KryptoNyte revision | Change | 405,020-retirement short check |
|---|---|---:|
| [Paired](https://github.com/Ypologist/KryptoNyte/tree/9bf31ad4eb6bc3d2032db4a9740f17674a7cf1c1) | Eight FIFO heads, original control | 315,194 |
| [First four-wide](https://github.com/Ypologist/KryptoNyte/commit/14cb011318ab1cf6f8fbcfb8a9c41ed3dd67030b) | Independent physical names, pooled scheduler and precise retirement, two products | 135,130 |
| [Rejected trial](https://github.com/Ypologist/KryptoNyte/commit/be199a63aa3a485e9fb997c3d79b7c83a2c893ec) | Fall-through intake and four products. Allowed a younger write on simulator exit | 128,152 |
| [Direct cores](https://github.com/Ypologist/KryptoNyte/commit/d815cf852290269a8ad57729da01ab7249d98003) | Exclude the host doubleword, grant supervisor access explicitly in the test | 128,154 / 89,471 for four / eight |
| [Crest Twin](https://github.com/Ypologist/KryptoNyte/commit/595c348d87998f4b11caeb9359a26873714f8be6) | Shared cache, two four-lane contexts, retirement revalidation | 164,735 for one active slice |

These are short Clang whole-program clocks. The longer runs below use
different binaries. Fresh elaboration at the reviewed head reproduced all
direct hardware except assertion source line numbers, and the twin
hardware exactly. Keep the release pin, CPU history and measurements separate.

## Full RV64GC measurements

Use the CPU recipe above with a clean external EEMBC v1.02 checkout at
[96a71e4](https://github.com/eembc/coremark/tree/96a71e474305e2ba177bcc5427a46f5429582bc8)
and the matching external port. The scripts verify source and port identities
and both ELF SHA-256 values. No benchmark source or binary is included.
The compiler is riscv64-unknown-elf-gcc 14.2.0+19 with LLD 21.1.8.

```
-march=rv64gc -mabi=lp64d -mcmodel=medany -ffreestanding -fno-builtin
-nostdlib -DITERATIONS=100 -DTOTAL_DATA_SIZE=2000 -O3 -funroll-loops
```

The checker streams all architectural events through the successful
host store against the matching Spike log, including CRC checks. A first
validation run matched every event but closed the logging pipe before
Spike finished. The [bounded reader](https://github.com/Ypologist/KryptoNyte/blob/7758a3c4e75cb6e66d2c84fa255861e4b6d05ccc/tests/sim/summit/workloads/bound.cpp)
drains the terminal polling instructions and rejects any different
post-exit instruction. The performance reference had 1,421 such spins,
validation 2,726. They contribute no work to the tables. The timer
interval uses retirement indices [11,905, 34,371,243) and
[11,978, 34,364,941) respectively. The counter difference is in instructions.
The first and last occupied clock both count, even for a partial group.

| Input | seedcrc | list | matrix | state | final |
|---|---|---|---|---|---|
| 0, 0, 0x66 | e9f5 | e714 | 1fd7 | 8e3a | 988c |
| 0x3415, 0x3415, 0x66 | 18f2 | e3c1 | 0747 | 8d84 | 844d |

An independent native check used the stock POSIX port and GCC 15.2.0.
Run in the clean source directory with an absolute scratch path in `OUT`.

```sh
cc -std=gnu11 -O2 -I. -Iposix -DITERATIONS=100 -DTOTAL_DATA_SIZE=2000 \
    -DFLAGS_STR='"-O2"' core_list_join.c core_main.c core_matrix.c \
    core_state.c core_util.c posix/core_portme.c -o "$OUT/native"
"$OUT/native" 0 0 0x66 100
"$OUT/native" 0x3415 0x3415 0x66 100
```

Both native outputs match the five CRCs. The native duration check
prints an error because the runs take less than ten seconds. Do not
publish a CoreMark score or use the host timing to estimate RTL speed.

## Recompute and audit

After every simulator process exits successfully, run in this directory.
The old and new CPUs use their own simulator outputs on the same images.

```sh
python3 -B collect.py . --paired "$OUT/paired" --crest4 "$OUT/crest4" \
    --crest8 "$OUT/crest8" --single "$OUT/twin/perf-1" --dual "$OUT/twin/perf-2"
python3 -B report.py --write
python3 -B report.py
python3 -B -m unittest discover -s . -v
python3 -B ../validate.py --herd "$LITMUS/model-results/herd.logs"
```

* `direct.csv` has both timer receipts and the whole-program counters.
  Histogram position zero counts empty clocks. Position i counts clocks
  with i events. The precise fallback can account for additional
  retirements outside an active window.
* `slots.csv` partitions slots during active window clocks. Each row has
  its own population at admission, issue and retirement. The nine
  retirement bins mean inactive, full, end, long, binding, load, store,
  control and other. The first two lose zero slots. A correction can
  affect several boundaries. Never add their totals.
* `interrupt.csv` selects the Crest8 timer event and seven retirements
  from `interrupt.py` at zero waits. The verifier checks the saved PC,
  cause, memory sample and both retirements on clock 315.
* `spatial.csv` counts one application body per row with its own relocated
  reference. The two application wrappers differ after CRC checking.
  Overall clocks include the dispatcher and rendezvous. Makespan spans
  the two timer intervals. Simultaneous grants are whole-harness counts.
* `litmus.csv` is the Crest Twin fixture's `outcomes.csv`. The validator
  compares each of 144 RTL observations and 36 Spike checks with the
  pinned model when given its `herd.logs`. These are samples of allowed
  outcomes. They establish neither exhaustiveness nor ISA certification.

No mapped period or area is available for the added paths. The direct
experiment exposes ordinary untranslated memory with independent
bank handshakes. The shared experiment uses the cached top. Linux
exercises the protected hart. These are three different contracts.

## Device regression

See the [separate machine interrupt correction](https://github.com/Ypologist/KryptoNyte/commit/cd66cedea16079cdebd31bb704afab4d13a685c5)
and [cross-top check](https://github.com/Ypologist/KryptoNyte/commit/5fd3a9fe78d34df928ba21171391d3d8d44d5488).
The public [machine interrupt definition](https://github.com/riscv/riscv-isa-manual/blob/main/src/priv/machine.adoc#L1277-L1308)
distinguishes the controller's SEIP line from the writable bit. On a
protected simulator preceding the fix, both wait settings fail at the
second assertion, exit 4. On the corrected control both pass, exit 1.
The test ELF hashes to
`948fda37cb3172ec51a276474baac3569499d18d67be2daf8d497cc7079dc611`.
Follow the KryptoNyte instructions for the protected simulator with
the same OpenSBI and Linux images as the earlier boot experiment.
Keep the two boot.sh output directories under `LOGS/linux` and
`LOGS/extra` respectively. To regenerate `boots.csv` run from chapter20.

```sh
python3 -B boots.py "$FW" "$IMAGE" "$BASIC" "$EXTENDED" "$LOGS" --seip
```

The original control and spatial recipes are separate from this
protected-hart check. The performance simulations used the earlier
revision and no platform UART stimulus. No clock count is transferred
between these experiments.

## External comparisons

* [XiangShan Nanhu presentation, slide 18](https://talks-pubs.xiangshan.cc/slides/20211206-RISC-V-Summit-Yungang-Bao-XiangShan.pdf#page=18) reports a separate RV64GCB 100-iteration run.
* [Kunminghu V3 CI job 160087719229](https://github.com/OpenXiangShan/XiangShan/actions/runs/51778012251/job/160087719229) prints ten iterations, 3,210,795 instructions, 1,069,721 cycles and CRCs e9f5/e714/1fd7/8e3a/fcaf. See [the parameter source](https://github.com/OpenXiangShan/XiangShan/blob/869d375d119a645b0dbb314fb1c9d2403f14053a/src/main/scala/xiangshan/Parameters.scala). The defaults alone do not identify that run's elaborated machine.
* See [the chapter's vendor references](../README.md) for the ten-macro-operation Olympus comparison. None of these results shares the local RV64GC executable and timer contract.
