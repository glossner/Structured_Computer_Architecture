# Replaying D7 and accounting for four slots per clock

The input is the exact four-bank, eight-row D7 at KryptoNyte
`cf96c53c486a8f6eac3fd42c0d21c43dc986346a`. Compare the 22 original
images first, then the 21 rebuildable programs at each optimization.
The archive's O1 label is membership only. The 21+21 matched builds use
Clang 21.1.8, RV32I/ILP32, identical inputs and harness. The archived DSP
binary is 356 bytes. A separate 316-byte Zmmul binary is not in this model.
Source observations, the testbench observer and finite-window scheduler are
in [the Chapter 19 ILP supplement](https://github.com/glossner/Structured_Computer_Architecture/tree/1c784d1369a8e46ef147a1f536e0a0a83041d25a/Latex/chapter19/ilp).

## Run the comparison

Generate the images and raw streams with [the ILP replay](../ilp/replay.py).
Set `WORK` to its output directory. Use a scratch directory for the executable
and counters. Keep each build's own input and seven-word retirement stream.
A recent C++17 compiler and Python 3.11 or later suffice for the timing replay.

```bash
c++ -O3 -std=c++17 -Wall -Wextra d7.cpp -o "$WORK/d7"
python3 replay.py "$WORK" --select rv32i_bench coremark --modes stock P M FCBSUW
python3 replay.py "$WORK"
python3 fir.py
```

The first command after compilation is a small calibration. The second runs
all 38 settings for 43 inputs. It checks SHA-256 of each code image and
retirement stream, all stock replay counters and each mode's clocks,
retirements and redirects. The FIR script uses the D7 Verilator probe and
independent reference checker built by the ILP replay. It creates a fresh
`$WORK/dsp` folder. The control is the original archived program. Three
separate straight-line schedules compute 1,024 outputs with constants
implemented as adds and subtracts. The issue and redirect counts in
[fir.csv](fir.csv) cover the stated retirement interval. They can include
overlapping work at the boundaries. The instruction counts are exact for
the named PC range. The archived FIR shares one edge with its neighbour.

The seven little-endian words are PC, instruction, destination register,
result, address, store mask and data. The functional checks precede timing.
The replay uses correct-path outcomes, real dependencies and the image for
wrong-path fetch. It cannot validate the architectural values of a proposed
new processor. The clock and area of a different circuit require separate
hardware measurements.

The first joint cross-row commit and early-load model could double-book
the single memory port when another row supplied a retiring store.
The corrected lookahead covers all eligible retiring rows. The model
asserts the port bound. Only the corrected rows enter this comparison.

## Calibration

The timing model starts cold, reads the actual image on speculative paths,
uses the D7 direction table (64 weak-not-taken saturating counters, retirement
training) and resolves predicted conditional and direct jumps at decode.
JALR defaults to sequential prediction. The dynamic correct-path cursor
stops at a wrong prediction and resumes after retirement recovery. Every
correct-path PC, instruction and rd must match, and every commit sequence
number is checked. Loads and stores use a zero-wait 4 MiB scratchpad.
This is the benchmark execution profile without faults, fences, atomics,
interrupts or device reads. It is not a conformance or exception simulator.

The ordinary queue has eight rows. Each packet occupies one row even when
short. Dispatch checks room and reserves up to four names, with 32 spare
physical names and delayed returns. Each source binds to the most recent
producer including earlier lanes. WAR and WAW add no readiness constraints.
The first grant opportunity follows dispatch by two clocks. A non-load
consumer can issue four clocks after its producer's grant. A grant can
first retire six clocks later. Memory is serviced only at the in-order
head, at most once per cycle. A dependent load consumer must wait until
two clocks after load retirement. A popped row or partially consumed
memory group can leave an unusable snapshot. Recovery suppresses one
edge of grants and may leave a much longer retirement gap.

`calibration.csv` lists 47 compared baseline counters per program, including
cycle and retirement counts, grants, correction classes, groups, front stops,
ready/issue histograms and empties. The counts are compared as integers.
The short textbook program and the three long FIR controls also compare
every event edge for cycle number, ROB rows, pending count, grant mask,
grant PCs, redirect and retire PCs. Program-wide aggregate matches on the
other images do not imply event-by-event equality or validate oracle timing.
The measured columns and the separate prior ILP schedules in `traces.csv`
come directly from observations.csv and are checked separately. They are
never credited to the calibration. `diagnostics.csv` includes measured
dispatch-to-grant and grant-to-retirement means by instruction class.

## Three independent budgets

Each ledger accounts for exactly four times total cycles, including fill,
recovery, the final store edge and work still in flight. Numerators are in
`conservation.csv` and fractions use the slots column as denominator. Never add the three
ledgers. A slot has one label **within** a ledger under a specified
precedence. These accounting labels do not imply that removing a cause
would save that many cycles. Use matched interventions for that question.

1. **Supply.** A blocked cycle is cleanup, ROB only, names only or both.
   Among advancing cycles, separate empty decode slots, suffixes cut by
   predicted transfers and valid instructions. Count entries removed
   between decode and rename, between rename and the next register, and
   before dispatch. The final split of dispatched entries is architectural
   retirements versus discarded or trailing work. The first pilot
   obtained the three discard counts from adjacent-stage differences.
   `front0..4` are advance, ROB only, name only, both and cleanup cycles.
   `pkts1..4` count dispatched packets by occupied positions. A predicted
   transfer can both shorten a packet and leave another cycle empty.
2. **Issue.** Set aside cleanup first. Form a sequence of candidate counts,
   each capped at four. Start with ungranted operations in the window,
   then remove immature entries, operations waiting on a load, operations
   waiting on another source and operations blocked by older stores in
   early-load models. Mixed-source waits charge load first. Each difference
   is an exclusive slot count. Reduce the eligible count to distinct banks,
   then to real grants given the modeled ports. Divide grants into useful
   retirements and excess, including wrong-path grants and tail work.
   Empty pending means no ungranted operation, even if the ROB holds many
   completed entries. Stock has four integer lanes attached to their banks.
   There is no separate execution-port deficit after bank selection.
   Memory service is deferred to retirement, so zero explicit stock issue
   port losses says nothing about load latency. `ready4` includes four
   or more eligible entries. The ready histogram excludes cleanup.
3. **Retirement.** Assign the remaining slots of each cycle to the first
   boundary preventing a longer prefix. Recovery from cleanup until the
   first nonempty commit overrides other labels on empty edges. Then
   classify post-pop, no row, post-memory interlock or the first blocked
   instruction. Separate readiness, execution/address flight, one final
   cycle to the registered snapshot, a memory cut, correction and row end.
   A newly granted head counts as in execution here. A memory op that ends
   a row can have row-end slack. `idle0..5` instead match the hardware's
   zero-retirement cycle bins of recovery, stale post-pop, no row, waiting
   for grant (including a grant at this edge), in flight and completed
   awaiting snapshot. Head type and post-memory counts overlap those bins.
   Measured memory conflicts count another ready memory operation cut off
   by the port, not all instructions behind it.

## Timing interventions

Letters compose. All keep width four, the actual correct-path instruction
order, true register dependences and in-order commitment. They model
schedules, not new RTL or clocked implementations.

| Mode | Deliberately changed assumption |
|---|---|
| stock | Calibrated D7 |
| P | Perfect direction **and** target. Preserve first-taken cutoff and redirect-to-target packet gap. |
| F | P plus seamless four-instruction correct-path packets across as many basic blocks as needed. |
| D | F plus direct dispatch, unlimited names and no front-end pipeline. ROB space still limits admission. |
| N | Unlimited names only. |
| W | Double to 16 four-slot rows and 64 spare names. |
| R | Remove post-pop gap only. This is a diagnostic, not a specific retirement RTL variant. |
| C | Commit the ready prefix across rows, no post-pop or post-memory gap, still at most one memory retirement unless M. |
| U | Select the oldest four ready entries across banks. |
| B, A | Make the non-load grant-to-consumer interval two or one clocks. Keep the completion age. |
| S | Single early load port shared with head stores. Wait for **every** older store still in flight to have issued at least four clocks ago. Load use at +4. |
| L | As S, but perfect byte disambiguation skips non-overlapping stores. |
| J | As L with a one-clock data and load-use interval. |
| M | Parallel one-clock memory with no memory retirement cut. Still uses ordinary completion age and exact overlapping-store constraints. |
| I | D+C+M+U+A and one-cycle maturity and completion in 32 slots. A greedy ideal schedule, not a proven optimum. |

With L, J or M all correct-path addresses and widths are known from the
trace for disambiguation. Every live overlapping older store must have
ready address and data by the modeled interval. A retired store is visible.
Disjoint ranges can bypass. This models ideal forwarding of the needed
bytes. It honors the true source dependencies of the load and stores, with
stores visible only at commit. It does not implement a data path, store-set
prediction, miss handling, fences or replay. Wrong-path work occupies
resources. Unknown wrong-path addresses supply no useful data. S also
blocks wrong-path loads behind every pending older store. Comparing S
against L isolates the optimistic knowledge of byte ranges. L against
J isolates the shorter data interval. J against M also changes the
retirement barrier, so the difference is not purely a port count.

`bounds.csv` includes the separate Chapter 19 greedy 16/32/64-instruction
models. They use exact byte conflicts including store-store and prior-read
ordering, width-limited admission, issue and retirement, unit latency and
perfect control flow. `trueCP` keeps only true dependencies without a
width or window limit. `orderedCP` adds the other memory-order edges.
Neither infinite-resource critical-path ratio is attainable IPC. The
prior scheduler and I differ in stage boundaries and disambiguation.
Keep them separate.

`model.csv` gives per-mode cycles, IPC, geometric means, equal-clock
savings and the register period at which the advantage would disappear.
`attribution.csv` reports conditional deltas. `overlap.csv` subtracts
the sum of isolated cycle savings from the actual joint saving. A positive
value means complementarity, a negative value overlapping or adverse effects.
`rank.csv` ranks seven isolated controls by equal-clock elapsed-time
potential. Equal-clock arithmetic uses D7's 656.5394 ps TT mapped register
period only as a common ruler. It is not evidence that any hypothetical
schedule can run at that clock. The period needed to break even is that
period times baseline cycles divided by modeled cycles. Throughput and
estimated execution time for built variants use their own measured
cycles and separately mapped periods.
