# Can the next block arrive in time?

Start with the one-hart [Tag control](../throughput/README.md). Read
[the lab](../../04_19_4r_blocks.tex) alongside these measurements.
The experiments are review proposals. Neither the release pin nor
the original measurements change.

## Change one feature at a time

| Design | Fetch choice | When can a waiting consumer wake? |
|---|---|---|
| [Tag](https://github.com/Ypologist/KryptoNyte/tree/02fb96469d66876ef0f6092d33ee1c03080bddc9) | Decode | Binding read |
| [Tandem](https://github.com/Ypologist/KryptoNyte/commit/8762f29d833a4445c439b8da48d14aa0ae3143a5) | Tentative successor, checked in decode | Binding read |
| [Scout](https://github.com/Ypologist/KryptoNyte/commit/12db074913f36a39ee44af9a611f8dcf07a19b98) | Decode | An eligible preview or the binding read |
| [Coupled](https://github.com/Ypologist/KryptoNyte/commit/12db074913f36a39ee44af9a611f8dcf07a19b98) | Tentative successor, checked in decode | An eligible preview or the binding read |

The links above identify the changes. The [verification change](https://github.com/Ypologist/KryptoNyte/commit/9ce52641e0b10192829a7c771c5e1cbe9db95d7c)
checks ownership across an early wake and later confirmation. The
[geometry tests](https://github.com/Ypologist/KryptoNyte/commit/f7fdd43e85f43ea910db89d2e474ad8a2a5c922a)
limit the observer to the four banks and eight rows it actually tracks.
The same 32-position ROB, 80 physical names, single data port, direction
table and return stack apply in all four runs. The table predicts
a packet, which may cross a fall-through branch. It can follow only
one taken edge per clock. The decoded successor is still speculative.
The oldest retiring correction restores committed ownership and return
history, even if a younger correction reached writeback earlier.

Apply previews only to the stable, private 4 MiB scratchpad. A load
carries the count of preceding stores, modulo 64. The two counts can
differ by no more than the 32 live positions. No unknown store may be
skipped. A pending binding request owns the port, even when it stalls.
A permitted preview can forward but cannot retire, fault or write.
The in-order read still runs. A later error cancels the speculative
work. With external writers or device reads, keep permission low.
The experiment does not implement a coherent load queue.

## How to check an observation

* [sizing.csv](sizing.csv) replays all 43 correct paths. A packet
  ends after four instructions or a nonsequential edge. Each size
  starts cold per image and trains immediately. Only 32 entries
  were built. Hardware trains from retirement after two registers
  and also encounters speculative paths.
* [pilot.csv](pilot.csv) compares the same three images across all
  designs with additional passive taps on Tag. Count a dispatched
  control up to and including its writeback edge. `multiTaken` counts
  active edges with at least two such predicted exits, even if they
  are later squashed. The measurement starts after dispatch. It
  excludes instructions still in fetch and decode. `follow` and
  `retry` compare fetch and decode. `redirects` compares retirement
  against the architectural outcome. No counter measures two taken
  targets fetched in one cycle.
* [suite.csv](suite.csv) contains the three new designs, each on
  22 original and 21 O3 images. The control comes from
  [Tag's original record](../throughput/suite.csv). The program,
  image SHA-256, expected mailbox value, number of retirements and
  digest of the ordered seven-word records must agree with
  [the frozen references](../ilp/observations.csv). The words are PC,
  instruction, destination, destination value, store address, mask
  and write data. The binary-only DSP image returns 1,809. Its
  presence in the O1 archive does not identify its compiler flags.
* [slots.csv](slots.csv) partitions four times the clocks for each
  new run. Charge cleanup first. Other edges with no ready request
  lose four slots. With R eligible entries and G actual grants,
  scarcity accounts for `4 - min(R,4)` and bank conflicts account
  for `min(R,4) - G`. At program end split all grants into useful
  retirements and excess work, including work abandoned at the stop.
  The six counts sum to the entire budget. Different selections
  would change later readiness. Full Tag traces lack these taps,
  so the complete slot partition is limited to the new designs.
* [causes.csv](causes.csv) groups the counts by cohort. The recovery
  interval, cycles blocked on ROB space and early-value distances
  overlap the slot accounting. Of candidate loads, count those clear
  of stores, offers, deliveries, then confirmed rereads. `lead` is
  summed over the last group. A reread checks address and data.
  Confirmation alone does not show that a dependent grant moved.
* [interaction.csv](interaction.csv) calculates savings on the same
  program. The interaction is `Tandem + Scout - Tag - Coupled` in
  clocks. A positive result means that the joint saving exceeds
  the sum of the two isolated savings. No timing credit is assumed.
* [cadence.csv](cadence.csv) compares six directed runs per new
  setting with [the control](../throughput/cadence.csv).
  [fir.csv](fir.csv) includes complete-run hashes and the separate
  arithmetic intervals. [kernel.csv](kernel.csv) converts only the
  latter to time. Every schedule computes the same 1,024 outputs.
  The ALU and LOAD checks sample register results. STORE and the
  compiled kernels also check the actual writes.
* [timing.csv](timing.csv) and [stages.csv](stages.csv) use the
  [matched ASAP7 method](../../CHAPTER19.md). Each register group
  gives the worst path **ending** there, including clock-to-Q and
  setup. Summing groups would count different paths. Static timing
  uses TT 0.70 V, 25 °C, 2 fF, 50 ps input transition, zero I/O delay
  and an ideal 1,000 ps constraint. Area is mapped cell area in µm².
  The external scratchpad, clock tree and routed wires are absent.
* [time.csv](time.csv) and [cohorts.csv](cohorts.csv) pair each
  observation with the period of its own processor. Microseconds
  equal clocks times period in ps divided by 1,000,000. Divide
  total retirements by total clocks for weighted IPC. The geometric
  mean gives each program equal weight. `parity_ps` is Tag's total
  picoseconds divided by the candidate's clocks. A win requires
  lower elapsed time. `o1-source` is the subset with O3 mates.
* [algorithms.csv](algorithms.csv) pairs the 21 common programs
  at each optimization level with [Flow32](../products/flow/totals.csv)
  on RV32I plus Zmmul. Compare the same useful outputs across ISAs.
  The binaries, retirement counts, processor and timing are different.
  The historical DSP binary and separate long filters are excluded.

## Repeat and inspect

Use the [proposed Chisel, test commands and exact map scripts](https://github.com/Ypologist/KryptoNyte/blob/19f9676a96113524b77ecbbfc297451db99dc6c4/physical_design/asap7/BLOCKS.md#reproduce-the-measurements).
Use [19f9676](https://github.com/Ypologist/KryptoNyte/tree/19f9676a96113524b77ecbbfc297451db99dc6c4)
for the hardware, harness, evidence and commands together. The
production Chisel last changed at [ecf2cf4](https://github.com/Ypologist/KryptoNyte/commit/ecf2cf4ac25a03a8be4b8de58c9857e595c4dcaf).
That revision keeps the original generator output for Tag.
An initial refactoring moved its PC expression to an intermediate
wire. Although the intended function was the same, the RTL hash
changed. Restoring the historical expression at its enable recovered
the original hashes without changing any of the three tested designs.
This matters when comparing a few percent of runtime.

Inspect the [tests on the proposed branch](https://github.com/Ypologist/KryptoNyte/tree/19f9676a96113524b77ecbbfc297451db99dc6c4/rtl/DeepNyte/rv32i/src/test/scala/scabook/riscv).
The warmed three-block loop must fetch the target words on consecutive
clocks and execute its exit store once. In the held-load test the
second block can issue while an older load waits. An error on that
load leaves no younger retirement. With a waiting older store,
permission to preview is insufficient until the store is accepted.
All three designs also run the 40 RV32I reference programs with
and without memory waits. The tests do not certify a complete ISA.

To check the published tables without running synthesis or simulation,
set `CHAPTER` to the absolute path to this book's `Latex/chapter19`.
The following checks use Python 3.11 or later.

```bash
python3 -B "$CHAPTER/summary.py" --check
python3 -B -m unittest discover -s "$CHAPTER" -v
```

To regenerate the inputs, use `CODE` for the exact KryptoNyte
checkout above, `W` for its experiment output, `ASAP7_LIB` for the
merged TT Liberty file and `LEF` for its matching cell LEF.
Reproduce the measurements first, including the sizing replay,
pilot and filter steps. Then run the following commands from
the textbook checkout. Use the [historical Tag replay](../throughput/README.md)
to regenerate the control independently.

```bash
set -euo pipefail
python3 -B "$CHAPTER/collect_blocks.py" --work "$W" --code "$CODE" \
  --out "$W/replay" --liberty "$ASAP7_LIB" --lef "$LEF"
for f in suite pilot cadence stages timing sizing fir; do
  cmp "$W/replay/$f.csv" "$CHAPTER/blocks/$f.csv"
done
```
