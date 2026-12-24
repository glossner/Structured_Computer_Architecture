# Diagnose a four-wide core

[Chapter section](../../04_19_4p_bottlenecks.tex) · [Accounting code](../taxonomy_tables.py) · [D7 model](../d7audit/d7.cpp)

An independent-add stream measures sustainable width. To judge program
performance use elapsed time for identical work. This lab joins the
existing Verilator observations and mapped paths, then changes one
scheduling assumption at a time in the calibrated scheduler. Only the
first comparison has circuit periods.

## Check the units first

[budgets.csv](budgets.csv) contains one row per original Sustained
image and a pooled row. Let C be elapsed cycles and I the number of
retired instructions. Read each row four times.

1. **Retirement clocks.** Add `retire_any` and the six `idle_` bins to
   obtain C. The observer charges recovery, stale snapshot, absent
   head, pending head, in flight, then complete but awaiting a snapshot.
   Stop at the first match. A pending head can be granted on this edge.
2. **Supply slots.** The `supply_` columns sum to 4C. Separate cleanup
   and ROB holds before counting advancing packets. Sustained has no
   physical-name blocks in these runs. Empty positions on advancing
   clocks, cuts or cancellations between fetch and decode, losses on
   the next two transfers, excess dispatched work and I account for
   the rest. A mask lost on a flush and a suffix cut on a prediction
   cannot be distinguished at this port. The earlier [D7 model
   ledger](../d7audit/conservation.csv) records them separately.
3. **Issue slots.** The `issue_` columns also sum to 4C. Separate
   cleanup, no pending work, pending but none ready, one through
   three ready, capped eligible entries competing for a bank, excess
   grants and useful retirements. Excess includes the unfinished
   tail. A grant can belong to a squashed instruction.
4. **Retirement slots.** The `commit_` columns charge four positions
   for each idle clock, count the unfilled positions on productive
   clocks and finish with I. This also sums to 4C.

The four views describe the same execution. Never add across views.
The [observer](../ilp/probe.hpp) uses front[0] for an advancing edge,
including a possible empty fetch mask. Raw ROB blocking can coincide
with cleanup. Capped ready counts exclude cleanup. The bank numerator
uses slots. Holes at dispatch equal four times rows allocated minus
instructions dispatched. Divide by four times allocated rows for
empty positions per allocation. A row may remain allocated after a
partial commit. The grant-to-retirement sums count clocks for retired
loads or stores only. Divide by the matching instruction count. That
residence time includes time spent behind older operations.

The per-image Test column uses the lowest D7 replay cycle count among
P, A, M, C, U and W, breaking ties in that order. Its Saved column
uses hardware time from Sustained to Tag. The strongest single model
change does not attribute the measured improvement of a different
machine.

## Compare the real implementations

[steps.csv](steps.csv) records 560 same-image observations. Specu and
Early have the original 22 each. The twelve D7 settings have 22
original and 21 rebuilt images each. The original inputs include the
archival FIR/dot program. The 21 source-backed images have paired
Clang 21.1.8 RV32I/ILP32 builds at O1 and O3. [steps_total.csv](steps_total.csv)
also gives the matched O1 subset. All time savings compare against the
named control on the same images. Use the raw periods from the
[hardware records](../records.json). The primary period is 1,000 ps
minus register-to-register setup slack in the common ASAP7 RVT TT
flow at 0.70 V and 25 °C with a 2 fF load. See [timing.csv](../timing.csv)
for all-path limits. Time in microseconds equals cycles times period
in ps divided by one million. The aggregate rate divides total
instructions by total cycles. The hardware estimates exclude routed
parasitics, energy and external memory.

Source revisions, directed tests, Spike runs and cell-mapping commands
are in the corresponding parts of the engineering record.

- [Two-wide Specu and Early](../../CHAPTER19.md#reproduce-the-two-wide-issue-and-recovery-controls)
- [D7, rejected Stream A and Sustained B](../../CHAPTER19.md#replay-the-d7-retirement-experiment)
- [BTB, return stack and Ahead](../../CHAPTER19.md#replay-the-d7-target-and-recovery-experiments)
- [Checkpoint and Prefix](../../CHAPTER19.md#recovery-controls-and-calibrated-replay)
- [Relay and Tag](../../CHAPTER19.md#replay-the-issue-and-retirement-audit)

An execute-time correction on a two-wide machine can disappear if an
older branch redirects. On the four-wide machine, Ahead parks a hint,
Checkpoint and Prefix recover a prefix, and Tag inherits Ahead's hint.
Use retired misses for the mean retirement gap. A count of speculation
attempts is a different denominator.

## Reproduce the additional schedules

Use the [existing image and trace procedure](../d7audit/README.md#run-the-comparison).
Set WORK to its scratch root containing o1 and o3 subdirectories with
code.bin and retire.raw per program. From Latex/chapter19, use Python
3.11 or later and a C++17 compiler.

```bash
c++ -O3 -std=c++17 -Wall -Wextra d7audit/d7.cpp -o "$WORK/d7"
python3 -B taxonomy/check_direction.py "$WORK/d7"
python3 -B taxonomy/direction.py "$WORK" "$WORK/direction.csv" --jobs 2
python3 -B taxonomy/direction.py "$WORK" "$WORK/joint.csv" --joint --jobs 2
cmp taxonomy/direction.csv "$WORK/direction.csv"
cmp taxonomy/joint.csv "$WORK/joint.csv"
python3 -B summary.py --check
python3 -B -m unittest discover -s . -v
```

[direction.csv](direction.csv) and [direction_total.csv](direction_total.csv)
compare eight policies. The driver checks both input hashes, all stock
output counters against [the original replay](../d7audit/traces.csv),
retirements, unchanged indirect misses and control totals. The earlier
calibration checks 47 measured counters per image against RTL. Only the
stock scheduler has that calibration. The small loop and alias tests
distinguish training a saved index from recomputing it after intervening
retirements.

Each image starts with weakly not-taken two-bit counters and zero
history. The finite Gshare variants use the low word PC bits XORed with
the same number of committed history bits. Increasing capacity also
lengthens history. A packet shares one history snapshot. All reads
precede training on that edge. Train completed architectural branches
at retirement in order, including multiple updates to one entry.
Neither wrong-path branches nor a held packet train. The predictor
has no guessed history to roll back. PerfectB sets conditional direction
from the correct path and leaves JALR sequential. This test supplies no
prediction port timing or physical implementation. The parity period
is a maximum budget to tie D7, not an estimated frequency.

[joint.csv](joint.csv) adds five schedules on the 32-entry window.
[joint_total.csv](joint_total.csv) also includes four existing [controls](../d7audit/model.csv).
B changes reuse latency. S permits a load when all older live stores have
issued at least four clocks earlier and the shared port is free. A head
store takes precedence. The schedule assumes correct byte forwarding
and retains committed store order. C admits a ready prefix across rows
and removes the post-pop and post-memory gaps. U selects across banks.
P gives perfect direction and target with the packet limit. F permits
a continuous four-instruction packet across any number of taken transfers
and removes target gaps. Only W increases the ROB to 64 and doubles
spare names. No synthetic row enters the cumulative processor tables.
