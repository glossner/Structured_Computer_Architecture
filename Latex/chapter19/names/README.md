# What does a free physical name buy?

Hold the ten-stage Retimed path fixed. Four issue banks, eight
four-slot ROB rows, two head snapshots, the predictor, the commit
rules and one ordered scratchpad port stay the same. These settings
do not include D7's drain, the product pipeline, or fusion. The
[separate window study](../products/window/README.md) changes ROB
capacity. This one changes physical names only.

## Revisions

| Key | Physical names | Free after reset | Physical tag bits | Tested public source |
|---|---:|---:|---:|---|
| credit64 | 64 | 32 | 6 | [Retimed, 9f93118](https://github.com/Ypologist/KryptoNyte/tree/9f931189828efd24105db3e6f75d7ba4a48270e8) |
| credit | 68 | 36 | 7 | [Credit, 224bffe](https://github.com/Ypologist/KryptoNyte/tree/224bffe63043c148542ab549ce72aa7d63e05f03) |
| names72 | 72 | 40 | 7 | [Names 72, 04ac5a1](https://github.com/Ypologist/KryptoNyte/tree/04ac5a1365b01c0c2444951bec416ad4b3d5e75f) |
| names76 | 76 | 44 | 7 | [Names 76, 04ac5a1](https://github.com/Ypologist/KryptoNyte/tree/04ac5a1365b01c0c2444951bec416ad4b3d5e75f) |

The earlier [Credit experiment](https://github.com/Ypologist/KryptoNyte/commit/3cd8736571d59ed8139fa880c02666b85c840f27)
sets `extraRegisters = 4`. In [GenerateDeep.scala](https://github.com/Ypologist/KryptoNyte/commit/c3aced440a50ebb7425e55812ebd224b7dd2970e)
we copy that setting with eight and twelve extras. [The blocked-load
regression](https://github.com/Ypologist/KryptoNyte/commit/aa9d19209ad715914beb73d9653c3b07915bdbf8)
holds the head for 40 clocks, reaches 40 reservations, checks the two
guards and retains the precise-prefix, sparse and recovery cases.
The settings are review proposals. The released textbook pin is unchanged.

## Read the counters

* [cadence.csv](cadence.csv) has six cases per setting, with histograms
  of grants and retirements. [trace.csv](trace.csv) shows the first 21
  edges of 32,768 independent additions, followed in the full test by
  three mailbox instructions. `free` is the count entering an edge.
  The collector checks the entire trace, including return of all names
  at the end. The recurrence adds `freed` and subtracts `allocated`.
  Use it here only because the sequence never redirects or faults.
  On recovery the processor restores ownership from its committed map.
* [suite.csv](suite.csv) preserves the image hash, result, ordered
  seven-word retirement digest, group histogram and counters for each
  of 172 simulations. Compare a given build and program across the four
  configurations. [times.csv](times.csv) pairs them against Retimed.
  [cohorts.csv](cohorts.csv) gives sums, weighted IPC, equal-weight GM
  IPC and time for all 22 O1 images and for the same 21 programs at
  O1 and O3. For the binary-only `rv32i_bench`, O1 means membership
  in the original archive. Its compiler options are unknown. All
  four configurations retire 6,511 instructions and return the expected
  numerical value 1,809. A test for a universal mailbox value of one
  would incorrectly reject this image. O3 excludes it.
* `robFull` counts a dispatch request blocked by full rows. `prfFull`
  counts a decode request with fewer than four free names. Both may
  fire together. On each edge the simulator records exactly one of
  `stop redirects wait port control waw refill raw full` in priority
  order. The generic `loadUse` bin is unused here. In this implementation
  `control` denotes blocked dispatch and `waw` denotes the remaining
  physical-name blocks. Neither is an instruction classification.
  [The shared logic](https://github.com/Ypologist/KryptoNyte/blob/04ac5a1365b01c0c2444951bec416ad4b3d5e75f/rtl/SpecuNyte/rv32i/src/main/scala/scabook/riscv/RiscvSpeculative.scala)
  defines `blockedRob`, `blockedPrf`, `advance` and `io.block`.
* [guards.csv](guards.csv) uses an additional per-clock observation
  of O1 `nettle-aes`. It partitions name shortages by actual row
  occupancy and the presence of a dispatch request. A full ROB without
  a request does not assert `blockedRob`. The collector checks the
  sample's priority codes and guards directly. Other programs supply
  aggregate counters only. Subtracting guards cannot recover their
  intersection or predict the number of saved clocks.
* [timing.csv](timing.csv) includes hashes, mapped cells, flops, area
  in µm², limiting endpoints and periods in ps, including I/O.
  [stages.csv](stages.csv) partitions registers by capture family.
  Period includes clock-to-Q, combinational delay and setup. The flow
  uses ASAP7 RVT TT 0.70 V, 25 °C, 2 fF, 50 ps input transition,
  zero I/O delays and an ideal 1,000 ps clock. There is no placement
  or extracted interconnect. Time in µs equals cycles times mapped
  register period in ps divided by 10⁶. All four miss the constraint.

## Reproduce

From the book root run `python3 -B Latex/chapter19/summary.py --check`
and `python3 -B -m unittest discover -s Latex/chapter19`.
The checker compares both controls with the [earlier data](../throughput/README.md),
reconciles every retirement histogram and priority partition, and
requires the same useful work, result, instruction count and trace as
the [frozen reference](../ilp/observations.csv). It also compares
each original program with the cumulative table.

For raw replay, use three clean checkouts at the exact revisions above.
Set `K64`, `K68` and `K87` to their absolute paths and `CH` to the book's
`Latex/chapter19` directory. Follow [the common setup](https://github.com/Ypologist/KryptoNyte/blob/04ac5a1365b01c0c2444951bec416ad4b3d5e75f/physical_design/asap7/RETIREMENT.md)
for the RISC-V tools, conformance harness, prepared `ASAP7_LIB`, `LEF`
and [image workspace](../ilp/README.md) `IMAGES`. Set `W` to a fresh
absolute scratch directory without spaces. Run the following in Bash.
The archived controls are reused in this revision. These commands
also describe how to reconstruct them without the archive.

```bash
set -euo pipefail
export LC_ALL=C ASAP7_OUT="$W/mapped"
for id in credit64 credit names72 names76; do
  name=$id
  case "$id" in
    credit64) src=$K64; name=retimed ;;
    credit) src=$K68 ;;
    *) src=$K87 ;;
  esac
  cd "$src"
  export KRYPTONYTE_REPO_ROOT="$src"
  p="$PWD/physical_design/asap7"
  s="$PWD/tests/sim"
  d="$W/raw/$id"
  mkdir -p "$d"
  bash tests/sim/check_window.sh "$name"
  sim="$s/build/${name}_sim"
  python3 -B "$s/issue_study/cadence.py" --build "$s/build" --out "$d" "$name"
  probe="$d/$name/0-independent-32768-0"
  "$sim" --bin "$probe/code.bin" --tohost 0x80040000 --max-cycles 500000 \
    --wait-cycles 0 --log "$d/stats.txt" --cadence "$d/cycles.txt" \
    --execution "$d/execution.txt" >"$d/retired.bin"
  cmp "$d/cycles.txt" "$probe/cycles.txt"
  python3 -B "$s/issue_study/retirement.py" --images "$IMAGES" \
    --reference "$CH/ilp/observations.csv" --sim "$sim" --out "$d" --jobs 2
  read -r addr limit < <(python3 - "$CH/ilp/observations.csv" <<'PY'
import csv, sys
with open(sys.argv[1]) as f:
    r, = [v for v in csv.DictReader(f) if v["build"] == "o1" and v["program"] == "nettle-aes"]
print(r["tohost"], r["limit"])
PY
  )
  D7_CALL_COUNTS=1 "$sim" --bin "$IMAGES/o1/nettle-aes.bin" --tohost "$addr" \
    --max-cycles "$limit" --log "$d/program.log" --cadence "$d/program.txt" >"$d/program.bin"
  "$p/map.sh" "$id" RiscvSpeculative "$src/rtl/DeepNyte/rv32i/generated/$name"
  "$p/sta.sh" "$ASAP7_OUT/$id"
  python3 -B "$p/budget.py" "$ASAP7_OUT/$id" "$W/budgets/$id"
done
python3 -B "$CH/collect_names.py" --work "$W/raw" --mapped "$W/mapped" \
  --code "$K87" --budgets "$W/budgets" --liberty "$ASAP7_LIB" --lef "$LEF" --out "$W/replay"
for f in cadence trace guards suite stages timing; do
  cmp "$W/replay/$f.csv" "$CH/names/$f.csv"
done
```

In the original book record the historical Retimed and its subsequent
fresh elaboration have separate RTL manifest hashes. The measured
periods, limiting registers, cell counts, area and per-program cycles
agree. Keep a single Retimed line in the final table.
