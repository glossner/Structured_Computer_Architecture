# DeepNyte on the fixed GU images

Chapter 19 v1.29.0. Start at [Pulse64](../carry64/README.md). The
[hardware and tests](https://github.com/Ypologist/KryptoNyte/tree/627722b7df31a523f7b3478923d930c089bce037)
are the merge of [change 104](https://github.com/Ypologist/KryptoNyte/pull/104).
The [circuit notes](https://github.com/Ypologist/KryptoNyte/blob/c7313e6117343b42a71b28a616a2209c5cf06451/tests/sim/issue_study/lsu/STRIDE64.md)
identify the Chisel functions, signals, cancellation rules and controls.
The book's introductory RV32I release stays pinned separately.

## Evidence

* [manifest.csv](manifest.csv) gives the exact revision measured for each
  elaboration, parent experiment and selection flags. All have four banks,
  four four-stage product lanes with bypass, 16 rows of four, 112 physical
  names, continuous row turnover, one-clock integer recurrence, an
  eight-entry return stack, parked early targets, two private read paths
  and eight store entries. A parked target waits for ordered validation.
  The new presets neither discard speculative work at the first branch
  indication nor expose speculative external writes.
* [observed.csv](observed.csv) holds timer and whole-run counters from
  hardware simulation. [times.csv](times.csv) derives time from measured
  cycles and mapped delay. The control comes from
  [the preceding study](../carry64/observed.csv). Instrumenting Pulse64
  again reproduced every performance field. The validation control is
  its existing checked run. The [two GU image references](../coremark/references.csv)
  fix the ELF input, compiler, flags, seed sets and iteration count. The
  full performance and validation streams are compared to Spike and the
  archived stream hashes. The timer counts both boundary clocks. The
  performance interval in zero-based record indices is [11291, 27864629).
  Native validation reproduces all five CRCs for each input. These short
  runs do not meet the duration requirement for a CoreMark score.
* [issue.csv](issue.csv), [functions.csv](functions.csv) and
  [hot.csv](hot.csv) use the performance timer. The last file is the union
  of the ten largest PC counts per core for empty clocks, retirements,
  redirects, grants and load edges. Resolve PCs with the linked ELF's
  ordered text symbols. Issue includes wrong-path instructions, split
  stores and tentative attempts. Non-granted slots have a priority
  classification. A ready-bank count is a separate observation before
  arbitration. Attribute each clock to the first retiree on or after
  that clock and a redirect to the preceding retiring PC. A correction
  is one event even when recovery lasts many clocks.
* [detail.hpp](detail.hpp) matches each retiring slot to its final grant
  by bank, row and PC. A grant gap is the difference between these
  timestamps. A split store uses its final grant. Each register source
  supplied by a timed load contributes one edge to the producer, even
  when both sources refer to it. [linked.csv](linked.csv) instead follows
  architectural definitions from the program prefix and counts sources
  at the consumer. Its taken column counts nonsequential next PCs inside
  the interval. It includes jumps. [direction.csv](direction.csv) and
  [seeds.csv](seeds.csv) train on the prefix and update immediately on
  the known path. The FIR rows of seeds.csv cover the whole programs.
* [memory.csv](memory.csv), [probes.csv](probes.csv) and
  [intervals.csv](intervals.csv) separate request pressure, accepted
  spacing and the delay to the next retirement after a store. The
  arithmetic, compiled call and read denial controls are in
  [integer.csv](integer.csv), [products.csv](products.csv),
  [fir.csv](fir.csv) and [ports.csv](ports.csv). Keep all 1,024 output
  comparisons and the original program and kernel boundaries.
* [timing.csv](timing.csv) uses the previous mapped ASAP7 RVT TT setup
  (0.70 V, 25 C, 2 fF, 50 ps transition, zero I/O delays, 1,000 ps
  trial clock, Yosys 0.52 and OpenSTA 3.1.0). Use the full register
  path for the primary estimate. All paths include the interfaces.
  The memory macro, board, routed wires and clock network are outside
  this experiment. None of these designs establishes 1 GHz closure.

## Reproduce the functional checks

From the book root, the following checks need no benchmark distribution.

```sh
python3 -B RTL/Chisel/scripts/check_kryptonyte_snapshot.py
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

For new measurements use Bash and absolute paths. Set K to the integrated
KryptoNyte checkout, B to this book and R to an empty scratch directory.
Follow [Carry64](../carry64/README.md) for the toolchain and IMAGES,
[CoreMark](../coremark/README.md) for GU (including reference, both
Spike files, and the checked performance rtl.raw), and
[the port study](../ports/README.md) for ASAP7_LIB. Keep the original
input hashes. The loop is intentionally explicit so one setting can be
tested before committing to all sixteen new full GU simulations.

```sh
set -eo pipefail
cd "$K"
export SIM="$K/tests/sim" CH="$B/Latex/chapter19" W="$R/cm"
export ASAP7_OUT="$R/mapped"
D="$CH/stride64"
L="$SIM/issue_study/lsu"
Z="$SIM/issue_study/d7mul"
new=(stride64 jet64 prism64 sprint64 trim64 glide64 crest64 spark64)
mkdir -p "$R"/{bin,checks,profile}
c++ -std=c++17 -O3 "$Z/check.cpp" -o "$R/check"
riscv64-unknown-elf-nm -n "$GU/gzu/code.elf" >"$R/profile/gu.nm"
riscv64-unknown-elf-objdump -d -M no-aliases "$GU/gzu/code.elf" >"$R/profile/gu.s"
for c in pulse64 "${new[@]}"; do
  bash tests/sim/check_window.sh "$c"
  bash "$D/observe.sh" "$c"
  for k in gzu gzu-validation; do
    if [[ $c == pulse64 && $k == gzu-validation ]]; then continue; fi
    python3 -B "$CH/lsu/coremark.py" "$GU" "$W" "$c" "$k" --sim "$W/bin/$c" --stream
  done
  if [[ $c == pulse64 ]]; then continue; fi
  ln -s "$SIM/build/${c}_sim" "$R/bin/$c"
  d="$R/run/$c"
  python3 -B "$Z/products.py" "$R/bin/$c" "$R/check" "$d/products" --units 4
  python3 -B "$L/fir.py" --observe "$CH/products/flow/flow.csv" "$IMAGES" "$d/fir" "$R/bin/$c"
  LSU_OUT="$R/micro/$c" bash "$L/fixtures.sh" "$c"
  LSU_OUT="$R/probes/$c" bash "$L/cumulative.sh" "$c"
done
python3 -B "$CH/carry64/integer.py" "$SIM" "$R/addi" "${new[@]/#/$R/bin/}"
python3 -B "$D/intervals.py" "$R/run" "${new[@]}" | cmp - "$D/intervals.csv"
```

The observer links the Verilator objects produced by the entry point.
The original C++ comparator reads the Linux stream while the driver
hashes it. Raw per-cycle dumps and duplicate GU traces are unnecessary.

## Replay and timing

The two timing studies have different rules. The greedy scheduler in
[bounds.cpp](bounds.cpp) reads the known PC path, removes false register
edges and retains overlapping byte dependencies, including earlier
readers. It can select on admission and retire across packet and store
boundaries. [bounds.csv](bounds.csv) compares a fixed number of occupied
instructions with a fixed number of complete rows. The schedule is one
counterfactual, neither an optimal bound nor a timing result. The relaxed
[floor calculation](floor.cpp) gives away a window, ignores aliases and
port competition, then applies explicit minimum grant and retirement
constraints. The selective two/five assumption is a sensitivity case.
[retire.csv](retire.csv) counts minimum active groups separately.

```sh
trace="$GU/gzu/rtl.raw"
for t in stream direction cold retire floor bounds; do
  c++ -O3 -std=c++17 "$D/$t.cpp" -o "$R/$t"
done
"$R/stream" <"$trace" >"$R/profile/path.csv"
"$R/direction" <"$trace" >"$R/profile/direction.csv"
for t in floor retire; do "$R/$t" <"$trace" | cmp - "$D/$t.csv"; done
{
  echo program,records,initial_N,initial_last
  for opt in o1 o3; do
    printf '%s,' "$opt"
    "$R/cold" <"$R/run/spark64/fir/spark64/$opt/rtl.raw"
  done
  printf 'gzu,'
  "$R/cold" timer <"$trace"
} | cmp - "$D/seeds.csv"
"$R/bounds" --self-test
python3 -B "$D/sweep.py" "$R/bounds" "$trace"
# Append --all to check all 56 schedules.
```

Each original mapping used the named revision in manifest.csv. To
reconstruct that exact input, elaborate in an isolated worktree at
each revision. Small changes of internal net names can affect synthesis.
[regeneration.csv](regeneration.csv) records the SHA-256 of each
sorted RTL hash file. The integrated generator changed 4 to 15 internal
identifiers in earlier observations. The comparison checks all generated
files and requires a one-to-one correspondence of tokens in the changed
module, with substitutions limited to declared internal names. Spark64
is byte identical. This source comparison does not promise the same
mapped netlist for renamed wires.

```sh
cd "$K"
for c in pulse64 "${new[@]}"; do
  sha=$(awk -F, -v c="$c" '$1 == c {print $2}' "$D/manifest.csv")
  work="$R/elaboration-$c"
  git worktree add --detach "$work" "$sha"
  (cd "$work/rtl/DeepNyte/rv32i" && KRYPTONYTE_REPO_ROOT="$work" sbt "runMain scabook.riscv.GenerateDeep $c")
  rtl="$work/rtl/DeepNyte/rv32i/generated/$c"
  python3 -B "$D/regeneration.py" "$c" "$rtl" "$K/rtl/DeepNyte/rv32i/generated/$c"
  if [[ $c == pulse64 ]]; then continue; fi
  (cd "$rtl" && sha256sum *.sv >"$R/checks/$c.rtl")
  bash physical_design/asap7/map.sh "$c" RiscvSpeculative "$rtl"
  bash physical_design/asap7/sta.sh "$ASAP7_OUT/$c"
  python3 -B "$CH/lsu/timing.py" "$K" "$ASAP7_LIB" "$ASAP7_OUT" "$R/$c-clock.csv" --cores "$c"
done
cd "$CH"
python3 -B -m stride64.collect "$R" "$R/checked"
for file in "$R/checked/"*.csv; do cmp "$file" "$D/$(basename "$file")"; done
```

Use an output path without spaces for Yosys. Worktrees and mappings
can be processed one at a time. Reproducing the measurements requires
the same dependency and tool versions as the preceding study. Compare
the hash files before interpreting any physical difference.

## Rejected results and test corrections

Stride64, Jet64 and Sprint64 all reduce performance clocks but increase
estimated time relative to Pulse64. Sprint64 extends provisional
consumption to integer writers and pays a longer issue path. Glide64
allows retirement sooner after a store. It improves one compiled filter
and slows the other. Crest64 combines the two independently useful
changes. Spark64 changes both initial history counter bias and the
position of a logically equivalent preview calculation. The assertion
checks the latter. There is no separate physical measurement of those
last two changes in isolation.

Use the accepted revisions above, not the first local drafts.
Within change 104, 8d40c2e corrected a local-history elaboration error,
c37be10 corrected preset initialization order and 60ea5fd retained
readiness for the observer. The 3ef1e33 probe correction matches
provisional grants to the following cancellation mask. 694c2bb adds
the held-memory and ordered-only challenge. The extra Sprint64
reservation assertion from 0525fa8 compiled after the test signal
name collision was corrected in 2070d68. None of the failed test
invocations supplies performance data.
