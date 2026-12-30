# Rechecking an RV64 pipeline decision

Start with the [register boundaries](../budgets.tex) and the
[original workload description](../comparison.tex). Use the same
architectural program for each design. Compare two toolchains on
one design before comparing two designs on one toolchain.

## Recompute from the checked tables

Run the following in `Latex/chapter20`.

~~~sh
python3 -B validate.py
python3 -B replay/compare_tools.py --check
python3 -B -m unittest discover -s replay
~~~

The first command also accepts `--herd` with the model log described
in the [laboratory instructions](../README.md). Omit `--check` on
the second command to regenerate both TeX fragments and the time
tables. This calculation uses only the small checked records.
A physical replay requires the tools and generated circuits below.

## What must match

1. Use [the replay toolchain](../../chapter19/replay/README.md).
   The original measurement rows in [runs.csv](../runs.csv),
   [mapping.csv](../mapping.csv) and [summary.csv](../summary.csv)
   remain fixed. [pins.json](pins.json) records their digests and
   the mapping tool and script identities. The optional memory-port
   group on isolated arithmetic blocks uses the
   [checked report reader](https://github.com/Ypologist/KryptoNyte/blob/b0abb8df8b05ef24fb21c3ab0da35d3fb64d308b/physical_design/asap7/report.py).
2. [checks.csv](checks.csv) gives the exact revision, elaboration
   preset, top, fingerprints, conformance count and timing fields.
   For each listed hart, run the matching `GenerateSummit` preset,
   Verilator build and `tests/sim/summit/regression.py --sim ... --act ...`
   from the [exported design](https://github.com/Ypologist/KryptoNyte/blob/ab2616ddac0c43d09dc37c78735ab0850028b095/tests/sim/REPLAY.md).
   Cut uses `piped` in place of the later preset hardcoded in that
   revision's protected build script. Capture uses `flight-hart`.
   W160, W320 and W640 use the wide-system build with presets `small`,
   `wide` and `large`. Check the per-program cycle counts as well as the
   totals. The hardware changes the result storage along with the
   reorder window. `window_rows.tex` uses only repeat maps whose
   unrestricted and register limits coincide.
   Select the `six` preset for the FP comparison at the revision in
   [checks.csv](checks.csv). Inspect the grant histogram in the original
   [run ledger](../runs.csv) and compare the two [per-program
   times](times.csv) using the periods of W320 and Six. Each timing
   estimate uses that program's own clocks on the corresponding design.
   Each comparison checks 159 architectural programs with added waits
   of zero and five. Twelve Zcb cases lie outside the specified ISA.
   The signature gate does not establish Linux or system-level coverage.
3. [guests.csv](guests.csv) identifies the 22 ELF files and Spike
   reference logs. The simulator version string alone did not pin the
   log format. Regenerate with the indicated Spike build and the flags
   `--isa=rv64gc --priv=msu -m256 --log-commits --log=ref code.elf`.
   Use the CRC-checking CoreMark image. The one-iteration workload and
   the separate timed GU100 experiment have different boundaries.
   Follow [evidence.py](../evidence.py) through the successful mailbox
   store. Compare every field of every program with the reference.
   The new runs digest covers the canonical CSV in program-name order
   with LF line endings, including all counters and the header.
4. Use the [SummitNyte mapping commands](https://github.com/Ypologist/KryptoNyte/tree/b0abb8df8b05ef24fb21c3ab0da35d3fb64d308b/physical_design/summitnyte)
   with the pinned Yosys, ABC, OpenSTA, library and constraints.
   The elapsed times in [paired.csv](paired.csv) are the sum of
   cycles times the matched period in ps divided by a billion.
   [times.csv](times.csv) gives microseconds per image. The columns
   with `all` include interfaces. IPC uses totals. These estimates
   omit placement, clock distribution and extracted wire delays.
5. Compare [units.csv](units.csv) against [the first mapping](../units.csv)
   only at the same module boundaries. The combinational integer lane
   has a virtual clock and no register pair. These units have no
   whole-program times. Neither a single unit nor a different cache
   configuration supplies the period for another design.

## Signature observation on the two cache controls

The [bank observer and reproduction instructions](https://github.com/Ypologist/KryptoNyte/blob/b20398619c5118f6df58f708b37079b24b0273cc/tests/sim/REPLAY.md)
apply only to these two early single-hart designs. Use each source revision
and target in [observer.csv](observer.csv) with the original
`tests/sim/summit/build-spatial.sh` and the archived ACT3 corpus.
The top is `Spatial` in both builds. In a separate directory relink the
observer to the same generated objects. Keep the simulator and archive
digests before and after. The file records the raw regenerated RTL and the
earlier manifest after checking every source file up to the firtool banner.

Each row counts passing signatures at one wait setting. The original driver
rejected 316 runs per core for effects after the host store. The intermediate
exit-loop check ran only on Cache. A blank cell marks the unrun comparison.
The final five bins count additional clocks from mailbox visibility to the
last acknowledged write. They come from the observer log on each test,
including zero. The set of passing cases and the input manifest match the
serial gate. The two event counts sum the verified exit retirements over
159 logs per setting, starting with the mailbox store. To check the
epilogue, use the [Spike log reader](https://github.com/Ypologist/KryptoNyte/blob/b20398619c5118f6df58f708b37079b24b0273cc/tests/sim/replay_spatial.py)
and compare the digest of its `records.sha256` with `loop_manifest`.
Both observer trials used the same 159 records. After the first store,
the expected sequence repeats a jump, AUIPC and a store. In 33 programs
the jump is compressed. The [event matcher](https://github.com/Ypologist/KryptoNyte/blob/b20398619c5118f6df58f708b37079b24b0273cc/tests/sim/replay_exit.inc)
checks PC, instruction encoding and the corresponding write or store.

No cache frequency or benchmark speedup is inferred from this
check. Use the original executable for program measurements.

## Cache bandwidth with a fixed backing beat

[cache_guests.csv](cache_guests.csv) links the two executable hashes
in [observer.csv](observer.csv) to a separate set of 44 program runs.
Use the original Spatial executable for each configuration, one hart
and eight clocks per backing beat. Run each of the 22 [images](guests.csv)
with `--harts 1 --latency 8 --elf code.elf --spike ref --cycles 500000000`.
Use [evidence.py](../evidence.py) to extract the counters. Filter
[runs.csv](../runs.csv) by design, sort by program and include the
header and LF terminators when computing the receipt hash. Every
field, including blanks, matched in the repeat. The executable
hash links the observer and program trials on the same build
machine. It need not be portable across build directories.

For the [ReadPair source](https://github.com/Ypologist/KryptoNyte/tree/c6e588b799e3e8bd6ed3a1efadb1f8d1115a52a2/rtl/SummitNyte)
inspect `Hierarchy.scala`. `io.stats.extra` counts accepted second
lookups. Subtract the two total clock counts independently for
each ELF. Neither of these caches has a matched whole-core map.

## User-mode CoreMark after the Terrace boots

[The four receipts](terrace_linux.csv) separate a fresh executable
hash from the 50 fields that repeated exactly. The firmware, device
tree, kernel, root filesystem, ELF, CRCs and user interval all enter
that comparison. Keep the CSV fields as strings when hashing the
sorted compact JSON object without `sim`. QEMU confirmed the same
CRCs. The Spike wrapper checked the number of user retirements,
without modeling the Linux scheduler or trap interleaving.

Follow the [original experiment](../terrace/README.md) with the
[580fdf74 scripts](https://github.com/Ypologist/KryptoNyte/tree/580fdf7446f491fddb43e4117d42081ca532bf67/tests/sim/summit/linux/gu100).
Use the original verified ELFs. Run the collector for group `linux`
against the new direct and cached logs. Supply the resulting CSV as
`--linux path/to/linux.csv` to the `check_terrace.py` command below.
Report the physical hart selected by each interval even when the user
process pinned itself to logical CPU zero.

## Four two-hart Linux replays

[platform.csv](platform.csv) records the generated file manifest,
executable, UART and counter log hashes for four fresh boots.
[systems.csv](../systems.csv) records the hardware origins and the
exact firmware, kernel, device tree and initial filesystem digests.
Recreate each row using [boots.py](../boots.py) on the fresh logs,
including the computed shell answer. The digest of each LF-terminated
row with its header matches the original. Do not infer a full
retirement trace comparison from matching these counters.

For Control, the repeated generator and simulator came from
`0eeb6189cfb19bdd1b9b75f8fbc5edd342db0f0a`. Its hardware sources
are identical to the `b6555cc` origin. Check the exact scope with

~~~sh
git diff --exit-code b6555ccfa7218d93666ffd77495fc959b6e3eeca 0eeb6189cfb19bdd1b9b75f8fbc5edd342db0f0a -- rtl/SummitNyte/rv64gc/{src/main,build.sbt,project,prepare.py}
~~~

Use [the same UART recipe](https://github.com/Ypologist/KryptoNyte/blob/f11dd54826c8f5b752a2d4194eaada95875ecf50/tests/sim/summit/linux/boot.sh)
for each run, at one timer tick per four simulator clocks. Use the
basic image for Control and Spatial, the extended image for
Protected and Guarded Twin. No CPU clock rate enters this check.

## Twelve isolated Cairn10 blocks

Use the [original timing laboratory](../blocks/README.md) and retain
its original 99 generated inputs. For the second run use the
[matched generator](https://github.com/Ypologist/KryptoNyte/tree/ea1e7d13c75ae8ad53a772d4e12bcd21f79cd2b1/tests/sim)
to export the CPU revision `54c145921222b6938016a8adc598b291c247d5b2`.
Keep the same HardFloat source and top names. From the exported
`rtl/SummitNyte/rv64gc` run the following commands with the environment
from that laboratory. Set `S` to the exported `tests/sim/summit` and
`PD` to the matched `physical_design/asap7` scripts. Use absolute
scratch paths without spaces for the map. Keep both original and
replayed netlists.

~~~bash
set -eo pipefail
export LC_ALL=C
python3 prepare.py
sbt 'runMain scabook.riscv.GenerateSummit cairn10'
SV="$PWD/generated/cairn10"
JOBS=1 bash "$S/check-intake.sh" "$SV" "$WORK/queue"
rtl=$(cd "$SV" && LC_ALL=C sha256sum *.sv | LC_ALL=C sort -k2 | sha256sum | cut -d' ' -f1)
while IFS=, read -r name top rest; do
    if [[ "$name" == name ]]; then continue; fi
    python3 -B "$PD/replay_point.py" "$name" "$top" "$SV" \
        --sha256 "$rtl" --lef "$LEF"
done < "$BOOK/Latex/chapter20/blocks/modules.csv"
~~~

[blocks.csv](blocks.csv) uses the units and endpoint fields of
[modules.csv](../blocks/modules.csv). The [report hashes](block_reports.csv)
bind each row to the new RTL, mapped circuit and two setup reports.
The timing parser accounts for the new Yosys statistics layout and
excludes hierarchy markers from physical cell counts. [The checker](compare_blocks.py)
uses the original launch, logic, setup and path-group consistency tests.
No sum over nested blocks represents chip area. The intake driver again
checked 40,828 presentations in 4,088 edges, including 31 precise
substitutions. These counts belong to the decoder test.

### The 188-flop difference

Repeat just the `short` map with the old RTL, a fresh output name and
its archived manifest hash. The resulting netlist and DFF dump were
byte-identical to the current map of regenerated RTL. Both synthesis
logs already differ in generic positive-edge flip-flops before
`dfflibmap` and ABC. The 1,176 other flops at that step take the
totals from 4,599 and 4,411 to 5,775 and 5,587. Mapped and STA
inventories agree within each build. Signal names can move across
hierarchical boundaries during flattening.

To test the mapped logic, set `FIRST` and `FRESH` to the two absolute
`netlist.v` paths for `InletShort`. With the matched Verilator, Yosys,
Python and `ASAP7_LIB`, run

~~~bash
bash "$BOOK/Latex/chapter20/replay/short/verify.sh" \
    "$SV" "$FIRST" "$FRESH" "$WORK/short-test"
~~~

The [driver](short/drive.cpp) samples the Verilated module after
each rising edge. [Stimuli](short/stimulus.py) use seed `0x1e7`,
three element widths, scalar and vector operations, rounding modes,
tails and delayed addends. The test resets the valid pipeline at
the start and again inside each sequence. [The comparison](short/check.py)
uses bit-parallel simulation of single-clock AND-inverter graphs made
from the Liberty functions and each mapped netlist. It checks the valid
signal on every port every cycle and gates data, tags and flags with
the reference valid signal. It uses the full symbol table because
the sidecar port map omits the three constant divide-by-zero flag
outputs. It checks those constants too. [Digests and counts](short/witness.json)
refer to this bounded comparison. Arithmetic ISA conformance,
universal equivalence, timing and full-processor performance are
different questions.


## Count dependent reads on Terrace

Use the [sbt 2 exporter](https://github.com/Ypologist/KryptoNyte/tree/fbcb192f801185bb037d712be5fa687af3b193d0/tests/sim)
and its locked environment. Export the original [Terrace study](https://github.com/Ypologist/KryptoNyte/tree/580fdf7446f491fddb43e4117d42081ca532bf67).
Keep the HardFloat checkout at `269c45fb57d39e6f9ffa9470b649a4cab978736e`.
Start in KryptoNyte. Choose fresh output directories and set `CHAPTER`
to the absolute path of `Latex/chapter20`.

~~~bash
set -euo pipefail
rev=580fdf7446f491fddb43e4117d42081ca532bf67
python3 -B tests/sim/replay_build.py "$rev" "$scratch/terrace"
export KRYPTONYTE_REPO_ROOT="$scratch/terrace" JOBS=2
cd "$KRYPTONYTE_REPO_ROOT"
bash tests/sim/summit/check-walk.sh
~~~

The translation test ran four walks concurrently in both modes.
The direct path completed 200 walks with 598 PTE transfers and two
accessed or dirty updates. The cache path completed 202 with 604
transfers and four updates. Both recorded five L2 TLB hits.
These counts describe the test with four clients.

For the independent cache experiment follow the [bank commands](https://github.com/Ypologist/KryptoNyte/blob/580fdf7446f491fddb43e4117d42081ca532bf67/tests/sim/summit/TERRACE.md#bank-controls).
Run the six shapes in [probes.csv](../terrace/probes.csv). Use
the exact [log layout and case list](../terrace/README.md) and
save the bank logs under `$runs`. In particular the small shape
includes 1,024 KiB. The half-line and three-way controls use only
32, 96, 128 and 512 KiB. The stride test and the dependent chain
have different address sequences.

~~~bash
cd "$CHAPTER"
for group in probes stride walk; do
    python3 -B terrace/collect.py "$runs" "$scratch/counts" --group "$group"
    cmp "$scratch/counts/$group.csv" "terrace/$group.csv"
done
python3 -B replay/test_terrace_replay.py
~~~

The three comparisons matched byte for byte. The tests retain the
replay digests and reconcile the 88 dependent traversals of 44 rings.
In [the port driver](https://github.com/Ypologist/KryptoNyte/blob/580fdf7446f491fddb43e4117d42081ca532bf67/tests/sim/summit/terrace.h#L166-L169)
the data-tag counter advances before `available` decides whether the
operation can finish. In [the dependent test](https://github.com/Ypologist/KryptoNyte/blob/580fdf7446f491fddb43e4117d42081ca532bf67/tests/sim/summit/terrace-probe.cpp#L130-L146)
every recheck occupies a clock. The equation `clocks = nodes + retries`
applies to that single chain. Several independent ports can retry or
complete on the same clock.

## Check memory ordering on five two-hart implementations

The [ordering test](test_ordering_replay.py) reconstructs the two raw
`outcomes.csv` files from [the original rows](../litmus.csv) and checks
their SHA-256 digests against the repeats. Compare each result to the
permitted set with `validate.py --herd` as above. Equal digests show
that these particular schedules repeated. Another permitted schedule
can produce a different digest.

Use the same 36 BASIC_2_THREAD tests and herd log at
[08728edcd99c](https://github.com/litmus-tests/litmus-tests-riscv/tree/08728edcd99c).
The runner uses each executable basename as the column label. Supply
these paths in order, using symbolic links if necessary.

| Executable | KryptoNyte source | Preset |
| --- | --- | --- |
| Protected | 9956a4ead737edaa7ad197d7a5984d5fde47fcaa | protected |
| Spatial | c11783fcdd6eb72a4bc4a819ee4813cddd94a36a | spatial |
| Twin | 3a1bf6b0390c412bac5d9581ebaf633749129cfc | twin |
| GuardedTwin | bbb7d561fb5ee3aee912112df6c1dee695219df7 | guarded-twin |
| read-pair-twin-1 | 87e26066acb7f774dfd22bded9b1ce9056361222 | read-pair-twin |

Use the [first runner](https://github.com/Ypologist/KryptoNyte/blob/3a1bf6b0390c412bac5d9581ebaf633749129cfc/tests/sim/summit/litmus.py)
with the first four executables. Use the
[port runner](https://github.com/Ypologist/KryptoNyte/blob/87e26066acb7f774dfd22bded9b1ce9056361222/tests/sim/summit/litmus.py)
with the fifth. The Twin implementation here is the later tested
snapshot. Its hardware matches `6e3976f`, which also records the paired
stream and FP tests. The revision of the earliest local Twin build
was not recorded.

~~~sh
python3 -B "$FIRST/litmus.py" "$LITMUS" "$OUT/four" \
  "$BIN/Protected" "$BIN/Spatial" "$BIN/Twin" "$BIN/GuardedTwin"
python3 -B "$PORT/litmus.py" "$LITMUS" "$OUT/port" "$BIN/read-pair-twin-1"
sha256sum "$OUT"/{four,port}/outcomes.csv
~~~

Each invocation also runs Spike once per test. Check the 36 common
observations before counting them once. The total is 612 + 180 − 36
= 756 observations, including 36 × 5 × 4 hardware schedules.

## Request counts and architectural results

The [Terrace procedure](../terrace/README.md) provides the source
revision, simulations and collector. The first 954 repeated signature
checks use 159 programs at two waits on each of Terrace4, Terrace8 and
the protected hart. Keep the separate extended 1,272-program gate
distinct. Save each run's gate.tsv and .sig files under test4/dir,
test8/dir or testpair/scalar as appropriate. Place the independently
collected probes.csv, stride.csv, walk.csv, streams.csv and chase.csv beside these
directories. From chapter20 run the following on the new results.

~~~sh
python3 -B replay/check_terrace.py "$RESULTS" "$BOOT/boot.csv"
~~~

The check covers 48 instruction-driven cache trials, 110 bank probes
and list traversals, and seven whole-program pointer chains. For the
last seven the repeat also compared each ELF and its zero-wait
retirement trace with the original files before collecting the table. It compares the 44 fields in the
basic Linux boot record that are independent of the new simulator
binary's identity. The firmware, kernel, device tree and initramfs
digests must still match. The reset-to-shell counter is separate from
the user-mode intervals.

## Replay the two 100-iteration inputs on direct memory

Use the binaries and timer boundaries in the [Crest experiment](../crest/README.md).
The [build exporter](https://github.com/Ypologist/KryptoNyte/blob/927da0a6c5ba2f06cdcf294dc7d52cb5a32979f0/tests/sim/replay_build.py)
prepared the source at each revision with the current profile. Use
[Paired](https://github.com/Ypologist/KryptoNyte/tree/9bf31ad4eb6bc3d2032db4a9740f17674a7cf1c1)
for the FIFO control and [7758a3c](https://github.com/Ypologist/KryptoNyte/tree/7758a3c4e75cb6e66d2c84fa255861e4b6d05ccc)
for Crest4, Crest8 and the common timer driver. The Paired version in the
22-program mapping experiment has different fetch logic. Its period
does not belong to this run.

Set `FIFO` and `CREST` to those two prepared trees and `RESULTS` to a
fresh directory. Follow the CoreMark build instructions above to
place each exact `code.elf` under the corresponding core and input.
Use the same pinned HardFloat checkout and Chisel tool settings.

~~~sh
for core in paired crest4 crest8
do
    tree="$CREST"
    if [ "$core" = paired ]; then tree="$FIFO"; fi
    (cd "$tree" && bash tests/sim/summit/build-wide.sh "$core") || exit 1
    for key in gzu gzu-validation
    do
        python3 -B "$CREST/tests/sim/summit/gu100.py" \
          --sim "$tree/rtl/SummitNyte/rv64gc/build/$core/VSummitSystem" \
          --out "$RESULTS/$core" --case "$key" || exit 1
    done
done
python3 -B replay/check_crest.py "$RESULTS"
~~~

The last command runs in `Latex/chapter20`. It checks both images, all 42
direct fields per run and 20 additional fields per Crest run against
the original tables. The timer excludes setup and validation. The
stream comparison includes them. Changing one issue loss to a
different category fails even if the total and the timer stay fixed.

[The six receipts](crest_runs.csv) identify each source, ELF, generated
file list, executable, timer log, counter log and observation. The
observation digest covers the two collected dictionaries in key
order, with a null slot record for Paired. Use `--exact` to compare
both log files byte for byte. Host paths and compiler options may
change the simulator hash on another machine. Record that hash
separately when repeating the exercise.

## Eleven complete maps and two cache-only comparisons

[system_rows.tex](system_rows.tex) uses the original design order.
The simulator and original row hashes cover the 22 reports per design.
Each repeated whole-core row requires 318 signatures, the input and
retirement checks and the corresponding timing report. The two
additional cache controls use the separate receipts above. No mapped
period is borrowed for either. See [checks.csv](checks.csv) for
the exact endpoints. All of the 242 individual time comparisons
use the same workload on the same hardware across the two flows.

To check the Split margin, divide the repeated Paired time in
picoseconds by the Split cycles. For each program, compare
`replay_us` within [times.csv](times.csv). Using `replay_all_us`
on both sides gives Split 17 wins instead of 15. That sensitivity
comes from Paired's instruction input. The repeated Split register
path still limits its unrestricted estimate.

For the separate Crest4 and Crest8 signature comparison and Twin
applications, use the same parent directory with
`python3 -B replay/check_crest.py "$ROOT" --exact --with-suites`.
[The suite checks](crest_verification.json) bind each timer to the
same simulator used for the two wait schedules. The aggregate hashes
cover nonempty signature files in sorted relative-path order, within
`dir` and `act` separately. The original and repeated files were also
compared one by one. Preserve `crest-twin/run-1-gzu` and `run-2-gzu`.
The two shared-application images include different startup code.
Their reproduced timer rows are checked per active hart. For two
harts, take the interval from the earlier start through the later
finish, counting both edges. The full-run grant counters have a
different boundary from that interval.

### Stopping the Terrace counters

For the ten bare-metal runs, append `--bare PATH` to the Terrace
checker command, with PATH the parent of `c4-cold`, `c4-warm`,
`c4-hit3`, `c8-cold` and `c8-warm`. The checker runs the original
collector on the logs. [The receipt](terrace_bare.csv) records SHA-256
for each pair of raw logs, the unchanged timer record and all 59
collected CSV fields (compact, sorted-key JSON of strings). It also
records the precise *first minus repeat* differences in the six
additional timed counters. Check the cold-address files and both
ELF digests before comparing warm runs.

The [driver change](https://github.com/Ypologist/KryptoNyte/compare/686c31c4166036f961ecca1f303404fd41d0f2b2...8792ffc924d2c2b1b954afcd0af888ac9f75583b)
clears the tracking flag after the final edge. In cold and warm
runs the repeat also names hart zero explicitly. The first run
counted one more instruction lookup and hit on the four-wide
system and two on the eight-wide one. The extra data lookup, hit,
acceptance and write occurred only at width four. These are specific
differences in the raw `timedHierarchy` line. The same six
whole-program counters match in both runs. Both `hit3` logs match
byte for byte. No tolerance is applied to the results.

## The ten-wide repeat

[ten.json](ten.json) links each KryptoNyte merge commit and elaboration
name to its simulator, two RTL inventories (core and metered Terrace
memory), and matching inventories of the directed test outputs. Use
`horizonfall` for the revision with fallback, elaborated as `horizon10`.
Rapids and Cove each have two builds. The 11 build keys are not the
12 policies printed in the clock comparison. A single executable can
run multiple policies, and a directed-only control has no guest row.

Use the exact `commit` recorded for the build and the toolchain at
[KryptoNyte's replay export](https://github.com/Ypologist/KryptoNyte/blob/fbcb192f801185bb037d712be5fa687af3b193d0/tests/sim/replay_build.py).
Retain HardFloat `269c45fb57d39e6f9ffa9470b649a4cab978736e`. From
the root of each exported tree use the matching preset, for example

~~~sh
v=tests/sim/summit
JOBS=1 THREADS=1 bash "$v/build-terrace.sh" fjord10 terrace-metered
~~~

Use the original instructions and drivers for the selected study.
Do not combine logs from different presets or use a rebuilt ELF in
place of the recorded guest. The two cold guests share the hashes in
[the Harbor table](../harbor/short.csv). Keep Grove/Fold/Weave at
1/3/1 for the two Rapids rows. For Cairn, cross `SUMMIT_GROVE` 1 and
2 with `SUMMIT_PREFER_ERROR` 0 and 1. The two control values select
First and Miss. There are three images per combination in
[grants.csv](../cairn/grants.csv). Compare the graph's timed interval
to the recorded endpoints and the other two guests to complete runs.
The two short programs have no timer marks. Do not subtract boot or
other overhead from just one side.

The recorded inventories count regular CSV, ELF, trace, vector and
log files. For each tree, hash each file and form a sorted list of
`sha256`, two spaces and the relative name with a leading `./` and
a newline. The repeat compares the SHA-256 of this list with the one
from the original run. The generator and the test runs have different
checks. The RTL files have different version banners, and some internal
signal names change. The audit verifies the retained paired hashes
and the documented counts. Supply both generated window modules to
recheck the exact simultaneous replacement against the file contents.

From `Latex/chapter20/replay`

~~~sh
python3 -B check_ten.py
python3 -B -m unittest test_ten
python3 -B check_ten.py --directed fjord10 "$FJORD_RUNS"
python3 -B check_ten.py --window fjord10 "$FIRST/PackedWindow.sv" "$REPEAT/PackedWindow.sv"
~~~

The first two commands use only the published files. The last two
require the actual directed output tree or modules named above.
Of the 21 companion tables, 19 were regenerated and compared byte
by byte. The Fjord transfer table uses fixed demand. The Cairn grants
table was checked against the policy, reference, output, interval and
training counters in the raw records. Neither is a new hardware run
in addition to the underlying measurements.
