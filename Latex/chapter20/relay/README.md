# Relay8 and the resource audit, v1.36.0

Begin with [Confluence](../confluence/README.md). Retain both private
windows, shared execution, load revalidation, the precise controller
and the cold Terrace cache configuration. The two policy bits affect
tentative operand availability. Neither grants permission to retire a load.

## Source and execution

[CPU PR 124](https://github.com/Ypologist/KryptoNyte/pull/124) is based on
[Confluence](https://github.com/Ypologist/KryptoNyte/tree/8cd1b6ca3fc9b0bf66937dca36acb775cbffa82c).
Use [the tested tree](https://github.com/Ypologist/KryptoNyte/tree/adc291ede3327a99441504d8684f44d808987f15)
and follow the [build and runner instructions](https://github.com/Ypologist/KryptoNyte/blob/adc291ede3327a99441504d8684f44d808987f15/tests/sim/summit/RELAY.md).
The [budget audit](https://github.com/Ypologist/KryptoNyte/blob/adc291ede3327a99441504d8684f44d808987f15/rtl/SummitNyte/rv64gc/OLYMPUS.md)
lists the public sources separately from the Chisel choices.

| Revision | Change |
| --- | --- |
| [2a43bb4](https://github.com/Ypologist/KryptoNyte/commit/2a43bb465d361e405a95ac4fe02d43c3a35ea8d3) | Relay.scala selects a tentative value or name, PackedWindow.scala copies it and validates the real result, Confluence.scala transports per-hart counters. |
| [fec1a4f](https://github.com/Ypologist/KryptoNyte/commit/fec1a4f0659b51edf25fc2e98758aeeedd24c99d) | Add a separate build preset, two runtime policy bits and checks on the accounting. |
| [ebc7675](https://github.com/Ypologist/KryptoNyte/commit/ebc76758528918e507eb1bb074e4fa2253f329f5) | Compare the first five programs with Spike. |
| [adc291e](https://github.com/Ypologist/KryptoNyte/commit/adc291ede3327a99441504d8684f44d808987f15) | Deny a previously trained load. Check the old destination, trap PC, cause, address and the older store. |

## Boundaries and reproduction

* **fault.csv** records the synthetic trained-fault example at wait zero
  with the value policy. The collector recovers the replay and trap
  separately, counts training retirements and checks the handler's CSR
  reads and the value still visible at the store address.
* **directed.csv** contains six programs, direct and cached memory, waits
  0 and 5, and masks 0 (off), 1 (value), 2 (store name) and 3 (both).
  The stream hash omits the clock and includes the ordered architectural
  events through the host store. The tests check exception metadata and
  memory separately. Offers include work squashed before verification.
* **rates.csv** records 64 independent groups and a dependent chain per
  operation. The multiply test fills four product positions. Rates for
  repeated independent groups use the interval between group starts.
  The event gaps are retirement observations. A gap of zero means two
  architectural events shared an edge.
* **groups.csv**, **threads.csv** and **demand.csv** contain the nine
  new 100-iteration runs in the original harness. Their source ELF and
  linked launch ELF hashes must match Confluence. The timed numerator
  sums the per-hart instruction counts. Its denominator is the interval
  from the first timer start through the last stop, including both ends.
  The remaining counters cover the entire launch. They include warmup,
  synchronization and speculative activity. Masks zero and three do
  not denote different architectures or clock periods.
* **comparison.csv** uses the earlier cold Confluence runs as controls.
  The additional off run must reproduce the one-hart performance
  control, including both histograms and timer boundaries. Positive
  saved clocks mean less work for the timer at fixed inputs. The IPC
  change in percent equals 100 times the control-to-candidate cycle
  ratio minus 100. Paired speedup compares twice the same policy's
  one-hart clocks with the paired envelope. Equal-work fairness is
  the smaller individual duration divided by the larger.
* **classics.csv** and **programs.csv** refer to the original 22 linked
  RV64GC images, separate from the 100-iteration runs. Each image runs
  alone from cold reset. Match its ELF hash, full retirement stream
  and completion code. FIR also has the two isolated masks. Totals sum
  retirements and clocks before division.

The short CoreMark control uses the LP64 port with a pointer-sized
integer and the CRC check. Its ELF SHA-256 is
`f5c06e6dbac570f70964c4671e32a4c5aad59fdca82ede869a1111f4294f0f6f`.
Require 405,020 retirements through the completion store. An older
build with a truncated pointer type must be excluded even if its ELF
has the same filename. The source of truth for all 22 hashes is the
Control cohort in [runs.csv](../runs.csv).

From this directory, run `python3 -B report.py` and
`python3 -B -m unittest discover -v`. To import a new set of verified
local runs, keep the simulator's stdout and stderr in rtl.log and save
an exit code of zero in pass.rc only after the comparison succeeds.
The GU hierarchy uses the output layout in the CPU recipe, the short
programs use PROGRAM/MASK and the assembly tests use direct and cached
subdirectories. All arguments below are absolute directories.

~~~sh
python3 -B collect.py . --gu "$RUNS" "$IMAGES" --classic "$SHORT" "$WORKLOADS" --directed "$PROBES"
python3 -B report.py --write
python3 -B -m unittest discover -v
~~~

Keep source and benchmark binaries in the controlled build environment.
These tables report clocks in RTL simulation. A physical time comparison
needs a separate, matched technology and timing study.
