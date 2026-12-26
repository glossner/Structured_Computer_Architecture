# Allocating and retiring one instruction at a time

Chapter 19 v1.31.0 starts from [Pivot64](../rejoin64/README.md) at
[cd20ee5b](https://github.com/Ypologist/KryptoNyte/commit/cd20ee5bdb06b5425d2920ce3c8482f60d705947).
The scalar release used by the introductory chapters is unchanged.
See [manifest.csv](manifest.csv) for each experiment's parent, generation
revision and detached gate revision, and [revisions.csv](revisions.csv)
for the reviewed branch heads and verified integrations. A preset is
an elaboration choice, not an instruction set extension.

## What is fixed

Four admissions, grants and retirements per edge, RV32I with Zmmul,
one hart, a 16-word predicted FIFO, up to one taken transfer per fetch,
an eight-entry return stack, execution-time correction, four bypassed
four-stage product lanes, one-cycle dependent integer grants, eight
independent store tickets, two private reads and one binding access.
A binding access owns the primary read port. Stores can fail at acceptance,
so the core never hides a potentially faulting store behind retirement.

The `loadGap` column is the measured nominal interval between grants for
a successful load and consumer. Flight's Chisel parameter of 2 schedules
the response for the second clock after selection. With `aheadRead` a
dependent may already be selected on the first clock. It can execute only
with validation. The second column in [memory.csv](memory.csv) gives the
injected delay. The pointer chain includes its entry from the preceding
store region. Keep exceptional intervals. For each failed provisional read
the execute veto identifies canceled grants before the test pairs grants
and retirements. Preserve the earlier command at its recorded revision
when comparing signal names.

## What the numbers mean

* [observed.csv](observed.csv) records both 100-iteration GU cases.
  [Reference images](../coremark/references.csv) and all architectural
  records, including setup and validation, are fixed. Compare the
  retirement binary stream directly with Spike, and the final memory
  values with the native CRC sets. The last CRCs are 988c and 844d.
  No official CoreMark score is implied.
* The interval starts at the return PC of the call to start_time and
  includes the call to stop_time. Each edge containing any timed slot
  counts once. Clip retirement to timed instructions. Keep activity on
  both boundary clocks, including any outside slots on the same clock.
  The prefixes `whole_` and field `total` refer to the entire run.
* [meter.hpp](meter.hpp) bins the count of ready instructions, capped
  at four, before bank and load limits. The first moment of this
  histogram is R. Let C be measured clocks, G grants and N timed
  retirements. The identity (4C − R) + (R − G) + (G − N) = 4C − N
  separates absent candidates, withheld grants and net excess attempts.
  The last term includes split stores, replay, wrong paths and boundary
  effects. It cannot assign all excess to branch prediction.
* The `live` and `pending` fields sum occupancy over clocks. The empty
  retirement bins prioritize the redirect interval, then no live head,
  a pending head, an issued incomplete head and a completed head.
  No row-snapshot discard is necessary. The `memEnd` counter records
  binding transfers, including successful stores. A correction can
  subsequently be annulled by an older branch. It is not an architectural
  conditional miss counter.
* [products.csv](products.csv), [integer.csv](integer.csv),
  [fir.csv](fir.csv), [ports.csv](ports.csv) and [probes.csv](probes.csv)
  retain the separate assembly, compiled kernel and injected wait tests.
  Both assembly FIR schedules contain 4,096 multiplies and 3,072 adds.
  Report the grant span, kernel retirement span and program clocks
  separately. The C intervals exclude the caller and include the return.
  Both optimization levels check every one of 1,024 outputs.
* [timing.csv](timing.csv) uses the existing Yosys 0.52 and OpenSTA 3.1.0
  flow with ASAP7 RVT TT, 0.70 V, 25 C, 2 fF, 50 ps transition,
  zero I/O delays and a 1,000 ps trial constraint. Registers and core
  multiplexers use standard cells. No placed wires, clock tree, SRAM
  access time or external fetch-return loop is included. In
  [times.csv](times.csv) all periods are ps, times ms, and speedup is
  Pivot64 time divided by the time for this same interval and image.
  The interface-inclusive column uses the limiting mapped path.
  Earlier configurations keep their own mapped evidence.
* [depth.csv](depth.csv) counts combinational cell arcs, including buffers,
  between the two flops on each worst register path in the timing reports.
  The maximum arc delay and its fanout refer to that single arc. The peak
  fanout anywhere on the path is recorded separately in the timing table.
  The report SHA-256 identifies the output used to count these arcs.

## Reproduce

From the book root, check the tables, negative controls and pinned snapshot.

```sh
python3 -B RTL/Chisel/scripts/check_kryptonyte_snapshot.py
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

For fresh measurements use the [GU setup](../stride64/README.md) and
[FIR controls](../rejoin64/README.md). Set K to an isolated checkout
at the exact gate revision, B to the book root, R to an empty scratch
directory, GU to the unchanged build and Spike directory, IMAGES to the
two filter images, and ASAP7_LIB to the matched library. Use absolute
paths. Substitute one preset at a time. The reproduction example uses
Pool64, whose generator and gate revision coincide.

```bash
set -euo pipefail
cd "$K"
export KRYPTONYTE_REPO_ROOT="$K" SIM="$K/tests/sim"
export W="$R/cm" ASAP7_OUT="$R/mapped"
CH="$B/Latex/chapter19"
D="$CH/packed64"
L="$SIM/issue_study/lsu"
Z="$SIM/issue_study/d7mul"
mkdir -p "$R"/{bin,checks}
c=pool64
bash tests/sim/check_window.sh "$c"
ln -s "$SIM/build/$c"_sim "$R/bin/$c"
LSU_OUT="$R/micro/$c" bash "$L/fixtures.sh" "$c"
LSU_OUT="$R/probes/$c" bash "$L/cumulative.sh" "$c"
python3 -B "$CH/carry64/integer.py" "$SIM" "$R/alu/$c" "$R/bin/$c"
c++ -std=c++17 -O3 "$Z/check.cpp" -o "$R/check"
python3 -B "$Z/products.py" "$R/bin/$c" "$R/check" "$R/run/$c/products" --units 4
python3 -B "$L/fir.py" --adjacent --observe "$CH/products/flow/flow.csv" "$IMAGES" "$R/run/$c/fir" "$R/bin/$c"
bash "$D/observe.sh" "$c"
for k in gzu gzu-validation; do
  python3 -B "$CH/lsu/coremark.py" "$GU" "$W" "$c" "$k" --sim "$W/bin/$c" --stream
done
rtl="$K/rtl/DeepNyte/rv32i/generated/$c"
(cd "$rtl" && sha256sum *.sv) > "$R/checks/$c.rtl"
bash physical_design/asap7/map.sh "$c" RiscvSpeculative "$rtl"
bash physical_design/asap7/sta.sh "$ASAP7_OUT/$c"
python3 -B "$CH/lsu/timing.py" "$K" "$ASAP7_LIB" "$ASAP7_OUT" "$R/$c-clock.csv" --cores "$c"
cmp "$R/checks/$c.rtl" "$ASAP7_OUT/$c/rtl.sha256"
```

Check both C retirements with `tests/riscof/issue_trace.py` against
the matching Spike log at tohost 0x80040000. Run all 40 RV32I and
four Zmmul architectural cases twice through check_window, first
normally and then with waits, as done by that script. The Scala tests,
lint, directed programs and additional 0/6/19-clock tests are distinct
gates. [collect.py](collect.py) takes a complete checked scratch
directory including command exit receipts, both revisions, simulation
records and mapping hashes. It refuses missing evidence.

## Separate trace experiments

Supply the original full GU reference retirements in 28-byte binary
records. These tools need no simulator timing inputs. Use the performance
and validation intervals as recorded, with a zero-based first retirement
and exclusive end.

```bash
for model in path direction hashed; do
  c++ -std=c++17 -O3 -Wall -Wextra "$D/$model.cpp" -o "$R/$model"
  for k in gzu gzu-validation; do
    read -r first end < <(python3 -c 'import json,sys
r=json.load(open(sys.argv[1]))
print(r["begin"], r["end"])' "$GU/$k/ref.json")
    "$R/$model" "$GU/$k/rtl.raw" "$first" "$end" > "$R/$k-$model.csv"
  done
done
```

[path.cpp](path.cpp) uses the existing [instruction decoder](../ilp/ilp.cpp).
Start the timer with an empty scheduling window. Rename true register
dependences, keep the last store to each loaded byte, and assume all
addresses are known. A younger load waits at least two issue clocks
for an unretired aliasing store. Memory can supply two reads and accept
one store per clock. The oldest-four arm does not search beyond four
candidates when withholding a third load. Ready stores need both
sources. The model can end admission at a taken branch or supply four
correct words across arbitrary blocks. It charges no prediction misses,
privilege checks or rejected read probes. See [path.csv](path.csv).

[direction.cpp](direction.cpp) and [hashed.cpp](hashed.cpp) compare
correct-path predictor choices. Warm the tables using the program
before the timer, clear the miss counts, then train immediately after
each conditional. Infer taken from a nonsequential architectural next
PC. Equal-target fall-throughs are indistinguishable from not-taken.
[direction.csv](direction.csv) and [hashed.csv](hashed.csv) retain both
sweeps. The latter includes scheme 2 with a local history XOR its
three-bit right shift. Hardware trains at commit. The model has no
speculative state or physical timing.

For the two replay rows in the chapter, select `(rows, bits, fold, scheme)`
in [hashed.csv](hashed.csv). The `(256, 2, 0, 0)` control gives 288,555
and 295,539 misses. The `(512, 10, 8, 2)` experiment gives 209,224 and
221,095. Subtracting these gives 79,331 fewer performance misses and
74,444 fewer validation misses. The measured hardware corrections belong
to [observed.csv](observed.csv), a separate count.

Use these experiments to choose
comparisons, never to attribute an IPC score to hardware.

## Locating the stalled producer

[The diagnostic](prefix.sh) supports Flight64, Harp64, Turn64 and
Span64. Only the Harp64 build includes attribution of producers. Run it on the
same generated objects as the metered program. The normal driver
runs through the final CRC. This separate diagnostic stops at the
first complete retirement edge with at least 600,000 records. The
timer starts at the same return PC, and only this diagnostic clips
the end deliberately. Compare every byte against the full reference
before interpreting any counts.

```bash
export W="$R/prefix"
mkdir -p "$W"
bash "$D/prefix.sh" harp64
TIMER_BEGIN=2147486276 TIMER_END=2147486292 METER="$W/harp64.meter" \
  "$W/bin/harp64" --bin "$GU/gzu/code.bin" --tohost 2147745792 \
    --max-cycles 5000000 --log "$W/harp64.log" > "$W/prefix.raw"
test "$(wc -c < "$W/prefix.raw")" = "$((600003*28))"
cmp -n "$((600003*28))" "$W/prefix.raw" "$GU/gzu/rtl.raw"
riscv64-unknown-elf-objdump -d "$GU/gzu/code.elf" > "$W/gu.asm"
python3 -B "$D/lineage.py" "$W/gu.asm" "$W/harp64.meter" "$W"
```

At admission first classify a correction, then queued words missing
from four, missing instruction credits for those words, then store
ticket limits. At issue start with fewer than four pending operations.
Subtract ready candidates, capped at four, from pending operations
capped at four. Classify any final suppression as correction, group
replay or port policy, in that order. Each ledger sums to four times
the clocks. Never add the two ledgers.

Charge each missing-operand slot to one of the oldest pending
instructions that cannot issue. Follow the first unavailable physical
source (A before B) through other blocked producers until a candidate
is eligible or already issued. An available half of a store can
itself be eligible. Charge once per slot, including possibly multiple
slots to the same root in a beat. This is an attribution convention,
not a count of independent critical paths or a prediction of time
saved. The binary and PC labels are needed only to regenerate the
aggregated counts. Repeat the prefix command with Flight64, Turn64 and
Span64 in lowercase to verify [prefix_runs.csv](prefix_runs.csv).
The additional records for these three machines are simple meter values
and do not require lineage.py. [lineage.csv](lineage.csv) includes every symbol,
and [prefix.csv](prefix.csv) reconciles the two ledgers.

[links.cpp](links.cpp) uses the same scheduler as path.cpp. Include
`links` in the shell loop above. For a ready single-cycle writer with an
adjacent, physically dependent OP-IMM successor, allow an unused fourth
grant without requiring another cycle for that successor's A source.
Policy 0 disables the link, 1 considers the oldest grant, 2 considers
any of the four, and 3 restricts both operations to Boolean logic or
shifts with the oldest grant as producer. The model can use any vacant
position. RTL requires lane 3 to be vacant. The table [links.csv](links.csv)
keeps both the continuous supply assumption and one that stops on a
taken transfer. In hardware the linked counter counts grant attempts,
including any later replay or squash. Both original instructions keep
their own architectural record. The ready histogram counts an eligible
companion once, and only when the spare lane is actually available.

## Why some attempts have no accepted row

* [Initial prediction pilot](https://github.com/Ypologist/KryptoNyte/commit/4cd325a1b7c674b91d704cbea560b8e56ba99f48)
  used the wrong not-taken saturation arm. The first 160,000 records still
  matched. PC 80005688 resolved not taken 884 times but the pilot predicted
  taken 879 times. [Correct the direction](https://github.com/Ypologist/KryptoNyte/commit/690d1f77559d6a097829b4ae5e2b9bbd68652dee)
  and test hysteresis. In a later pooled diagnostic at the same stopping
  condition, 884 instances retired, 898 executed and three predicted taken.
  These are short diagnostics on different schedulers. Discard performance
  claims for the defective implementation.
* [First pooled selector](https://github.com/Ypologist/KryptoNyte/commit/c4baec02afee3f0312d6d3a17e87f1604a322bea)
  issued PC 8000000c in three lanes on cycle 3. A singleton one-hot mux
  could leak a nonselected suffix. [Force a zero suffix](https://github.com/Ypologist/KryptoNyte/commit/2d15a3772a3711d1062d534583638dab7488825c)
  and check one-hot and disjoint selections in hardware. Do not use this
  pilot as a measured performance control.
* [Loom64](https://github.com/Ypologist/KryptoNyte/commit/c34d298f3e7a74e3538b42fdbc20e55bae31ae78)
  canceled all selections on a denied private data tag. The combined
  probe broke one-clock independent integer recurrence 12 and 14 times
  with six and nineteen clocks of wait. [Silk64](https://github.com/Ypologist/KryptoNyte/commit/8724b3788698a027a1062ed904ba6e1c9f8281fb)
  masks only consumers before grant. Reproduce Loom at the historical
  commit, not by enabling Silk in a newer checkout.
* On Flight64 the original fixture observer failed on two provisional
  attempts for the same consumer. [Expose the execute veto](https://github.com/Ypologist/KryptoNyte/commit/b69b0d89235e5b58ae06df80076b3df2d0a5e8a3)
  before pairing attempts to retirements. The detached gate generated
  exactly the mapped design. Re-link that driver to its Verilator objects
  for the fixture checks with D7_LOAD_RETRY defined. The subsequent build
  script keeps these signals visible for Harp64 even under optimization.
  The architectural checker, program and numerical results are unchanged.

The initial Span64 test expected the next operation on lane 3 without
checking that this lane was free. Fetch beyond the test's stop supplied
independent breakpoints. Although none could retire, one occupied lane 3.
At the original hardware revision the observed first pairing of lanes 0
and 3 was instruction indices (1,7). The [test-only correction](https://github.com/Ypologist/KryptoNyte/commit/2f47ff8ac62cede7ff91801e4e8ea240a1a0386a)
keeps this busy control and makes the unreachable suffix depend on the last
result for the free-lane case. The latter must issue (1,2) and (3,4).
Both must retire exactly the same intermediate values and perform one
word store of 0xffffffff at byte address 88. This change affects neither
hardware nor benchmark images.

## Re-elaboration check

[regeneration.csv](regeneration.csv) compares measurement RTL against a
fresh generation at the complete hardware and guide revision ea1d18a.
The later 2f47ff8 test-fixture change touches only test Scala. Hash
the ordered SHA-256 list of the generated SystemVerilog files. From
`Latex/chapter19`, use `python3 -B -m packed64.regeneration MEASURED CURRENT`
with the two generated directories for a core. The comparator is deliberately
strict. Pivot64 and Span64 are byte-identical. Harp64 and Turn64 each
differ by four one-to-one internal name changes. The other nine packed
controls differ beyond this test. Successive elaboration changes included
separate retry and halted gating, scheduling masks, expression ordering
and history indexing. This check does not prove equivalence for those
nine designs. Retrieve their measured and tested revisions from the
manifest for exact replay. Do not attribute a new synthesis of the later
source to a historical measurement.

[rejected.csv](rejected.csv) preserves both complete matched GU results
for Loom64 as failed controls. Matching output and retirement order alone
did not satisfy the independent-grant test. No value in this file
contributes to the accepted comparison. A fresh build can regenerate
these GU runs at c34d298, but its combined probe intentionally exposes
the defect.
