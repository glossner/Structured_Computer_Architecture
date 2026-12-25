# Sustained issue and retirement

[Chapter section](../../04_19_4o_cadence.tex) · [Common timing method](../../CHAPTER19.md) · [Original D7 control and compiler study](../ilp/README.md)

All new machines in this experiment execute RV32I only. The compiler,
data, loader, result mailbox, one ordered data port and direct-memory
timing follow the existing issue study. The 22 original images include
the unchanged archival FIR/dot image. The paired compiler comparison
retains the 21 source-backed workloads at each optimization level.

## Read a measurement

* [cadence.csv](cadence.csv) has 210 actual Verilator runs. There are
  21 non-SMT controls or variants and 14 SMT hardware and active-count
  combinations. Each executes six test cases. Every case includes
  the final mailbox store. All run directories contain their own event
  log. [directed.csv](directed.csv) gives grant and retirement
  histograms, longest full streaks and the slope between the two
  independent streams. The numerator of the slope counts additions
  across all active harts. Each denominator is a change in makespan.
  The 0 through 4 bins include fill and drain. A grant is a winning
  instruction, including speculative work. Each trace hash covers the
  ordered PC, instruction, destination, result, memory address, store
  mask and store data as seven little-endian words per instruction.
* [edges.csv](edges.csv) gives the first 28 clocks of nine probes.
  The shared commit owner is shown only when something retires.
  [harts.csv](harts.csv) counts each hart's zero through four grant
  and commit bins, with all harts measured over the whole makespan.
  The final edge is verified by walking every commit PC from
  0x80000000 in steps of four in that hart's long independent test.
* [loss.csv](loss.csv) reconciles the 126 non-SMT probes. For each
  clock, charge `width - grants` unfilled slots to the RTL's first
  reported block code, even when some grants win. The ten `cyclesN`
  bins sum to elapsed clocks. The ten `idleN` bins plus `extra` plus
  `retired` sum to width times clocks. `extra` includes squashed and
  unfinished work. These are coincident signals. For example, on
  Retimed, code 3 can accompany a full grant at edge 11. A missing
  grant is charged to code 1 two edges later. A lasting cause can be
  identified by following that packet and testing a controlled change.
  `recovery_clocks` records empty clocks after a retiring correction
  up to the next retirement. They overlap the slot counts.
* [suite.csv](suite.csv) includes seven complete sets of 43 runs
  with image and retirement hashes and observed counters. Missing
  fields are not available at that observation port. [execution.csv](execution.csv)
  adds runtime and time ratios against each immediate control, the
  number of unused slots and extra grants, and the original finite
  window schedules from [observations.csv](../ilp/observations.csv).
  `ideal32` uses four-wide issue and a 32-entry window on the correct
  path, unit latency, renamed dataflow, known memory addresses with
  required ordering and ideal ports. `latFour` gives every result four
  cycles. Both are schedules under assumptions. Neither reports RTL
  cycles or proves an optimal schedule.
* [cohorts.csv](cohorts.csv) separates original, matched original and
  O3. Total IPC divides total retirements by total clocks. GM IPC
  weights each image equally. Speedup divides the sums of estimated
  times for the same work. [shared.csv](shared.csv) covers 56 hart
  results for two and four contexts. [concurrent.csv](concurrent.csv)
  counts cycles once per batch. Copies uses as many CoreMark images
  as harts. Mixed always runs the same four jobs in order, with a
  barrier between pairs on two harts. The concurrent study samples
  these jobs only. [service.csv](service.csv) compares each job with
  the corresponding one-context machine from its own hardware family.
  The serial comparison sums the measured times for those same jobs.
  Service time starts at admission to a batch. Compute Jain's index
  from the ratios of single to shared cycles within each batch and take
  the minimum over batches. The worst slowdown uses each side's period.
* [timing.csv](timing.csv) covers eleven mapped configurations,
  including both 64-name and 68-name elaborations. The 64-name
  Retimed replay agrees with the historical measurements and retains
  its own hardware digests here. [stages.csv](stages.csv) partitions
  registers by capture family. Each row gives the worst path to that
  family. Its buffer contribution is already included. Netlist
  identity, clock and I/O settings are verified during collection.
  The register-to-register period in ps sets MHz as `1e6 / ps` and
  time in µs as `cycles * ps / 1e6`. All-path values include pins.
  These are pre-layout estimates. There is no power measurement.

### Decode the block codes

| N | In-order | ReorderNyte | Speculative windows |
|---|---|---|---|
| 0 | Full selection | Issue | No higher priority reason |
| 1 | Fill | Empty | No pending operation |
| 2 | Intra-group RAW | No grant | Pending without grant |
| 3 | WAW | — | Physical-name shortage |
| 4 | Data port | — | Memory conflict |
| 5 | Control cut | Paused control | ROB full |
| 6 | Load/use | — | — |
| 7 | Redirect | — | Redirect |
| 8 | Waiting for memory | Waiting for memory | Waiting for memory |
| 9 | Stop | Fault or halt | Fault or halt |

In-order selection reports the first cut even if earlier slots win.
Code 0 on the speculative port can have unused slots. The SMT port has
per-hart grants, commit ownership and contention, without that block
code. The raw redirect signal can include an end-of-test flush. Use
the retiring correction counters for the measured recovery gaps.

## Reproduce the experiments

The following are proposed source revisions. The scalar release pin
is unchanged. Use separate checkouts. The command snippets assume
a shell with the environment and tool versions in the
[experiment record](../../CHAPTER19.md). Use absolute paths.

| Shell name | Checkout and revision | Purpose |
|---|---|---|
| `K` | [D7 experiments](https://github.com/Ypologist/KryptoNyte/tree/6907ddde2586f97c63f83a3aeae0d499e76a65bb) | Non-SMT controls, Relay, Tag and common observation harness |
| `C` | [Credit](https://github.com/Ypologist/KryptoNyte/tree/6ce6259a44c26e2ee6004ae3c53ba7133a3925e1) | Four additional physical names and dense allocation test |
| `B` | [Original SimulNyte](https://github.com/Ypologist/KryptoNyte/tree/d24730626f61327635bdbbe1ccb16a15d9a96756) | Shared-lane control |
| `S` | [Solo](https://github.com/Ypologist/KryptoNyte/tree/48ef16c4329885afdeecd177141c0c4c24da675a) | Exclusive successor and shared workload driver |

For example, start with an up-to-date public KryptoNyte repository,
choose four new absolute worktree paths and use detached checkouts.
This leaves any existing branches and worktrees in place.

```bash
git -C "$REPO" fetch origin deepnyte-relay deepnyte-credits simulnyte-study simulnyte-solo
git -C "$REPO" worktree add --detach "$K" 6907ddde2586f97c63f83a3aeae0d499e76a65bb
git -C "$REPO" worktree add --detach "$C" 6ce6259a44c26e2ee6004ae3c53ba7133a3925e1
git -C "$REPO" worktree add --detach "$B" d24730626f61327635bdbbe1ccb16a15d9a96756
git -C "$REPO" worktree add --detach "$S" 48ef16c4329885afdeecd177141c0c4c24da675a
```

Set `W` to fresh scratch, `DATA` to this book's `Latex/chapter19`,
`IMAGES` to the unchanged `o1` and `o3` image tree from the
[compiler study](../ilp/README.md), and `ILP=$DATA/ilp`.
Use the public RVT TT Liberty and LEF from the ASAP7 setup. Run
the generators in their respective projects and build the ordinary
simulators. The named DUT gates also generate and build their targets.

```bash
set -euo pipefail
export LC_ALL=C ASAP7_OUT="$W/mapped"
mkdir -p "$W/tmp" "$W/budgets"
export TMPDIR="$W/tmp"
cd "$K"
(cd rtl/DuoIssueNyte/rv32i
 for i in 1 2 3 4; do sbt "runMain scabook.riscv.GenerateIssue $i"; done)
(cd rtl/ReorderNyte/rv32i && sbt 'runMain scabook.riscv.GenerateReorder')
(cd rtl/SpecuNyte/rv32i
 sbt 'runMain scabook.riscv.GenerateSpecu'
 for i in unified early combined balanced; do sbt "runMain scabook.riscv.GenerateControl $i"; done)
(cd rtl/QuadReorderNyte/rv32i
 for i in pair32 quad32 quad64; do sbt "runMain scabook.riscv.GenerateQuad $i"; done)
(cd rtl/DeepNyte/rv32i
 sbt 'runMain scabook.riscv.GenerateDeep'
 for i in retimed drain sustained ahead; do sbt "runMain scabook.riscv.GenerateDeep $i"; done)
for i in 1 2 3 4 ooo specu unified early combined balanced pair32 quad32 quad64 deep retimed drain sustained ahead; do
  ISSUE_WIDTH="$i" bash tests/sim/build_issue_sim.sh
done
for i in relay tag; do bash tests/sim/check_window.sh "$i"; done
(cd "$C" && bash tests/sim/check_window.sh credit)
(cd "$B" && bash tests/sim/check_simul.sh)
(cd "$S" && bash tests/sim/check_simul.sh --solo-mode)
tool="$K/tests/sim/issue_study/cadence.py"
python3 "$tool" --build "$K/tests/sim/build" --out "$W/checked-cores" \
  issue1 issue2 issue3 issue4 reorder specu combined balanced pair32 quad32 quad64 \
  deep retimed drain sustained ahead relay tag
python3 "$tool" --build "$K/tests/sim/build" --out "$W/checked-policies" unified early
python3 "$C/tests/sim/issue_study/cadence.py" --build "$C/tests/sim/build" --out "$W/checked-credit" credit
python3 "$tool" --build "$B/tests/sim/build" --out "$W/checked-smt" --smt simul1 simul2 simul4
python3 "$tool" --build "$S/tests/sim/build" --out "$W/checked-solo" --smt solo1 solo2 solo4
```

Replay and map the five single-thread configurations. `credit64`
is the newly generated `retimed` control.

```bash
for name in ahead retimed credit relay tag; do
  repo=$K
  key=$name
  if [[ $name == credit ]]; then repo=$C; fi
  if [[ $name == retimed ]]; then key=credit64; fi
  pd="$repo/physical_design/asap7"
  python3 "$repo/tests/sim/issue_study/retirement.py" --images "$IMAGES" \
    --reference "$ILP/observations.csv" --sim "$repo/tests/sim/build/${name}_sim" \
    --out "$W/$key" --jobs 2
  "$pd/map.sh" "$key" RiscvSpeculative "$repo/rtl/DeepNyte/rv32i/generated/$name"
  "$pd/sta.sh" "$ASAP7_OUT/$key"
  python3 "$pd/budget.py" "$ASAP7_OUT/$key" "$W/budgets/$key"
done
for mode in simul solo; do
  repo=$B
  if [[ $mode == solo ]]; then repo=$S; fi
  for group in single shared; do
    python3 "$S/tests/sim/issue_study/solo_study.py" --mode "$mode" \
      --images "$IMAGES" --reference "$ILP/observations.csv" --build "$repo/tests/sim/build" \
      --out "$W/jobs-$mode" --only "$group" --jobs 2
  done
  pd="$repo/physical_design/asap7"
  for h in 1 2 4; do
    key="$mode$h"
    "$pd/map.sh" "$key" RiscvSimul "$repo/rtl/SimulNyte/rv32i/generated/$key"
    "$pd/sta.sh" "$ASAP7_OUT/$key"
    python3 "$pd/budget.py" "$ASAP7_OUT/$key" "$W/budgets/$key"
  done
done
python3 -B "$DATA/collect_cadence.py" --work "$W" --mapped "$ASAP7_OUT" \
  --budgets "$W/budgets" --code "$B" --liberty "$ASAP7_LIB" --lef "$LEF" --out "$W/portable"
for t in timing stages cadence suite shared edges harts loss; do
  cmp "$W/portable/$t.csv" "$DATA/throughput/$t.csv"
done
python3 -B "$DATA/summary.py" --check
python3 -B -m unittest discover -s "$DATA"
```

The recorded run reused the verified Ahead data and the original
SimulNyte maps. It reused the original one-hart single runs and
CoreMark copies only after matching the archived simulator digest.
All other shared batches and both compiler settings for each new core
were measured directly. The two Retimed cohorts were run separately
then joined after checking every original counter. Shared memory
response schedules and per-hart references are identical for each
pair. All configuration and test paths above refer to public code.
