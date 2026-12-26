# Terrace memory laboratory • Chapter 20 v1.34.0

Start with the [direct Crest comparison](../crest/README.md) and
[KryptoNyte PR 122](https://github.com/Ypologist/KryptoNyte/pull/122).
The [reproduction commands](https://github.com/Ypologist/KryptoNyte/blob/580fdf7446f491fddb43e4117d42081ca532bf67/tests/sim/summit/TERRACE.md)
build the Chisel memory arrays, the processor and the independent probe
tops. Keep all generated files outside this textbook tree. The pinned
RV32 teaching release is unchanged.

## Scope and provenance

| Source revision | Experiment |
| --- | --- |
| [0bce042](https://github.com/Ypologist/KryptoNyte/commit/0bce04291708c1100a3650faa402256ce2f9a65f) | Direct controls in `../crest/direct.csv` |
| [440e272](https://github.com/Ypologist/KryptoNyte/commit/440e2724b07f48aa809a1c4f933647b89ff3e4b0) | Full-line Chisel storage, victim ownership and refill queues |
| [3fb752a](https://github.com/Ypologist/KryptoNyte/commit/3fb752a6c5570fb9631461669c626ac683c9e9e0) | Translation pool and interface to the existing precise hart |
| [686c31c](https://github.com/Ypologist/KryptoNyte/commit/686c31c4166036f961ecca1f303404fd41d0f2b2) | Verilated bank interconnect and meters |
| [8792ffc](https://github.com/Ypologist/KryptoNyte/commit/8792ffc924d2c2b1b954afcd0af888ac9f75583b) | Cache options, bank tests and counter-boundary correction |
| [fe35d7e](https://github.com/Ypologist/KryptoNyte/commit/fe35d7e699dddceed29e89900f1945aee4cfe13b) | Architectural ELF tests and explicit single-retire guard |
| [55cfc53](https://github.com/Ypologist/KryptoNyte/commit/55cfc53e83c75ce803f8a5ccb9397b22f3c9b0e6) | Static Linux application port and image builder |
| [fe5ed77](https://github.com/Ypologist/KryptoNyte/commit/fe5ed7785906fb2d7ea2548ee2af6a7855e33db9) | Four banked walkers, alias and capacity checks, explicit wide-fence assertion |
| [52e9ebe](https://github.com/Ypologist/KryptoNyte/commit/52e9ebe75d6e2ee118ac07c764781f216ee1a35e) | Spike user-image count and reproduction procedure |
| [580fdf7](https://github.com/Ypologist/KryptoNyte/commit/580fdf7446f491fddb43e4117d42081ca532bf67) | Independent verification of completed Linux receipts |
| [b752437](https://github.com/Ypologist/KryptoNyte/commit/b75243778658a07f65caa3131c713520ed03cd44) | Merged tree identical to the verified branch |

The initial measurement executables predate the final scripts. The
same processor and cache RTL were re-elaborated through the public
build commands. Two measurement details matter for reproduction.

* The first interval meter could count request-side probes on one
  post-stop edge. Use whole-harness request totals and only timer-edge
  grants, allocations, fill sources and queue states for timed counters.
  These are gated on the clock edge. The paired timer records check the
  exact same inclusive clocks and retirements. A separate first attempt
  assumed Linux logical CPU 0 always meant physical hart 0. The
  corrected interval follows the U-mode begin PC of the affined process.
* For longer pin delays the initial retry timer could make two addresses
  contend for one timer index. The final timer uses per-address credits.
  Default timing bypasses the timer. The controlled 128 KiB, three-clock
  trial was repeated with identical data. In the half-line control the
  early log printed the driver's two-port cap even though the elaborated
  shape accepts one read. The collector uses the elaborated width.
* The direct Linux jobs reached the shell, then the outer script failed.
  The script had changed while its child was running. Bash resumed at
  a stale byte offset after the child exited. The independent check now
  validates completed UART, hart and input records for each mode.
  It passed on all four original runs and rejected swapped seeds and
  incorrect mode. There was no change to the measured programs.

The [Vera hardware table](https://docs.nvidia.com/dccpu/vera-perf-tuning-guide/vera-cpu-and-superchip.html)
and [PMU guide](https://docs.nvidia.com/dccpu/vera-perf-tuning-guide/measure-workload-perf-hw-perf-counters.html)
give the published comparison. Our 64-byte lines, bank mapping, bus,
controller delays, exclusive data placement, prefetcher, replacement,
and rounded 2/4 MiB shared cache are teaching choices. The socket
latencies are in nanoseconds. No clock conversion or timing closure
is implied. L0 instruction events do not establish an L0 geometry.

## Records

* `bare.csv` pairs the existing two RV64GC images across widths 4 and 8
  and cold and address-primed starts. A third cold control at width
  four sets both instruction and data hit delay to three clocks. The timer includes the return PC
  after start and the call to stop. `begin` is a zero-based record index,
  `end` exclusive. `first` and `last` are inclusive simulator clocks.
  `records` and `cycles` include setup and the terminating HTIF write.
  The cold fill-address transcript supplies no data to the next run.
  `primeClocks` is the excluded cost of rebuilding its contents. Hashes
  identify the image and the fill-address transcript. The user must
  supply the original benchmark and port. No official score is computed.
* `boot.csv` records the unmodified two-core basic Linux smoke test
  from reset to the shell command marker. The firmware, kernel, DTB and
  initrd hashes match the original inputs. Use `runs/linux-linux` for
  the basic boot logs. Save an `inputs` manifest in the same order as in
  `linux/gu100/run.sh`, omitting the final application ELF.
* `linux.csv` records the pair of controls using the same protected binary,
  OpenSBI, kernel, DTB, initramfs and U-mode ELF per seed. The input hashes
  may change on local rebuilds. Timed work counts U-mode retirements on
  the selected hart, with the clock interval including kernel service.
  `total` runs from reset through the shell marker. The reference executes
  the Linux payload on Spike with successful affinity, write and exit
  calls. It verifies U-mode count and successful exit. The booted
  application separately reports all five checked CRCs. QEMU also
  checked them. Only bare-metal runs use full Spike differential streams.
* In those two files unprefixed cache events span the whole run.
  `roi_` quantities span the exact timer clocks. The `hist` and
  `timedHist` fields flatten a five-by-three histogram in row-major
  order. Row is accepted reads, column is accepted stores. Its 15 bins
  count disjoint clocks. `conflict` counts blocked bank requests, including
  fetch. `replay` counts unaccepted D requests. `coalesce` counts repeated
  misses on an outstanding record. `full` counts new misses refused
  at capacity. These four counts overlap. `mshrPeak` samples outstanding
  miss records before each edge. `iAlloc` and `dAlloc` count new entries.
  `snoopD`, `l2Hit`, `l3Hit`, `peer` and `ramRead` classify completed fills.
  A timer can begin or end with outstanding misses. `dDirty`, `l2Dirty`
  and `ramWrite` count dirty transfers out of the respective levels.
  `iHit` and `dHit` count successful probes including speculation and
  retries. Neither represents an architectural reference count.
* `walk.csv` contains 44 two-pass dependent chains driven at the bank
  interface. Each node spans one line. The `l1` field counts successful
  tag probes, including retry hits. For the serial default chain, count
  nodes served entirely in L1 by subtracting lower fills from nodes.
  `stride.csv` gives the equal-capacity conflict experiment.
  `probes.csv` gives separate controlled port, pressure and victim probes.
  A blank means the corresponding quantity was outside the test.
* `streams.csv` has eight small ELF programs at two waits on each
  of three targets. The `pair` rows run one protected hart on the
  two-core hierarchy. `chase.csv` covers larger RV64GC footprints on a
  single client with two-core geometry. Compare it with the bank driver
  only after accounting for instruction fetch and initialization.
* `litmus.csv` holds 36 Spike observations and four schedules of each
  two-core RTL test. Run the herd membership check using the pinned
  [litmus model inputs](../README.md). This is sampled evidence.
  Required schedules include waits 0, 1, 5 and 11.

## Validation and regeneration

From this directory, with Python 3 and the existing chapter data present,

```sh
python3 -B report.py
python3 -B -m unittest discover -v
python3 -B ../validate.py --herd "$HERD_LOG"
```

For a fresh experiment keep a working directory with `runs/` and
`logs/`. Use the commands in the linked KryptoNyte instructions.
Pass `runs` as the output root for `c4-cold`, `c8-cold` and their
`-warm` counterparts. Repeat the warm command at each width. For the extra
`c4-hit3` rows use the same `code.elf` in a fresh directory and
`TERRACE_L1=3 TERRACE_GU=1`, without priming or training. Put
Linux results in `runs/{user,direct}-{gzu,gzu-validation}`. The
prefix `user` denotes the cached Linux job. Record the two user
reference logs as `logs/uref-CASE` and two QEMU stdout streams as
`logs/qemu-CASE`. Supply a functioning Linux user-mode QEMU with
affinity support. The collector also expects the following logs.

* Save the directed programs to `runs/ports-{4,8,pair}/CASE.log`
  with both output streams redirected together and Python unbuffered.
  Use 32 KiB for the short chase and `chase-KIB.log` plus the ELF
  for the longer zero-wait chases on the protected pair.
* Keep `build.log`, `stride.log`, `walk-KIB.log`, `push-OPTION.log` and
  `walk-OPTION.log` under `runs/SHAPE`. Use each unique shape, option
  and size recorded in the CSVs. OPTION includes the environment name
  and value. Options for `walk` use 128 KiB. Record standard error too.
  `stride` is needed for the default, three-way and half-line shapes.
* Copy the two-core `outcomes.csv` as `litmus.csv`. Regenerate all
  other CSVs into a scratch directory and inspect the differences.
  The collector selects no preferred repetitions.

```sh
python3 -B collect.py "$WORK/runs" "$WORK/recomputed"
```

Only after reconciling the new records, run `python3 -B report.py --write`
to regenerate the panels. The checks reject changed workloads,
missing runs, CRC mismatches, inconsistent footprints and missing cycles.
