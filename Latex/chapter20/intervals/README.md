# One writer over 100 iterations

Each row in `solo.csv` represents an independent cold one-hart run. The
[GU100 build](https://github.com/Ypologist/KryptoNyte/blob/4054663e82b68b65e37fc3490410c24ec91dbafd/tests/sim/summit/gu100.py)
uses the verified EEMBC v1.02 sources, RV64GC, LP64D, a 2,000-byte data
size, GCC, `-O3 -funroll-loops` and 100 iterations. Retain both `gzu`
and `gzu-validation` from [the earlier comparison](../suite/README.md).
The checked images contain the five expected checksums for their seed
set. The exit test is part of acceptance. The CRC column identifies the
expected values embedded in each matched guest.

Use the [Harbor10](https://github.com/Ypologist/KryptoNyte/tree/617f68c49292d3680aa2a6f8c1a78a9e73b9f4f9)
and [Cairn10](https://github.com/Ypologist/KryptoNyte/tree/636338a4535fe6aef8b4870fb1dc1e18ec56f1cf)
source trees separately. In each one use `tests/sim/summit/build-terrace.sh`
with the indicated preset and `terrace-metered`. Use the
[same runner](https://github.com/Ypologist/KryptoNyte/blob/4054663e82b68b65e37fc3490410c24ec91dbafd/tests/sim/summit/duet.py)
throughout. Set IMAGES to the original build directory, RUNS to a new
directory, CHECK to the tests/sim/summit directory containing the runner
and BIN to the matching VConfluence executable. Set MODE to Harbor, First
or Miss. Use a clean shell for each invocation.

~~~sh
set -e
unset SUMMIT_DIRECT SUMMIT_REREAD TERRACE_PREFETCH SUMMIT_PREFER_ERROR
export TERRACE_GU=1 SUMMIT_GROVE=1 SUMMIT_FOLD=3 SUMMIT_WEAVE=1
export SUMMIT_RELAY=0 SUMMIT_BROOK=0 SUMMIT_TIDE=0 SUMMIT_AHEAD=0
export SUMMIT_BRANCHES=160 SUMMIT_LOADS=96 SUMMIT_STORES=64
export SUMMIT_WINDOW=160 SUMMIT_RESERVE=160 SUMMIT_LATE=1
case "$MODE" in
  Harbor) ;;
  First) export SUMMIT_PREFER_ERROR=0 ;;
  Miss) export SUMMIT_PREFER_ERROR=1 ;;
  *) exit 2 ;;
esac
for seed in gzu gzu-validation
do
  d="$RUNS/$MODE/$seed"
  mkdir -p "$RUNS/$MODE"
  test ! -e "$d"
  python3 -B "$CHECK/duet.py" --host-timeout 86400 --sim "$BIN" \
    --case "$seed" --harts 1 --images "$IMAGES" --out "$d"
  echo 0 >"$d/pass.rc"
done
~~~

First and Miss use one Cairn10 executable. The Harbor10 predecessor
has no choice of training writer. Its blank fields represent missing
instruments. The two later cases use the identical public predictor,
including the table sizes and histories. Both run plain TAGE. Statistical
correction, predicted data, unknown-store bypass, ahead hints and
prefetch are off. Startup warms the modeled hierarchy for the timed
region. Cache delays are the same 8/24/90 clocks throughout.

The independent Spike guest and the combined machine use different
launchers. The stream checker verifies the application from entry to
the post-checksum jump. It treats the rendezvous separately. Each
interval starts with the first retirement after the starting timer
call and ends with the call to the ending timer. The two clocks are
inclusive. The retirement count comes from the difference of reference
indices, so the boundary clocks need not contain ten timed instructions.

From this directory run

~~~sh
python3 -B collect.py "$RUNS" "$IMAGES" > "$RUNS/checked.csv"
cmp "$RUNS/checked.csv" solo.csv
python3 -B report.py
python3 -B -m unittest discover -v
~~~

`timed`, `first`, `last`, `clocks`, `timed_branches` and `timed_wrong`
use the timer boundary. The three pairs of `roi_*` fields sum pre-edge
occupancy and count saturated clocks for the live window, load credits
and store credits over that same span. The live window can contain
160 instructions, including instructions counted under the 96-load
or 64-store limits. These capacities cannot be added.

The remaining activity counters are for the whole guest. `noRetire`
and `retireTen` count empty and full retirement edges. `zeroSlots` and
`partialSlots` give the unused architectural retirement opportunities
on empty and partly occupied edges. Issue, replay, retry, redirects
and window pressure can coincide with one another. A direction error
is only one possible cause of redirect. `wholeTrained` counts clocks
with one or more retiring conditionals. The last five fields follow
the [Cairn10 training definitions](../cairn/README.md). These are
simulated clocks. The run does not measure a clock frequency or
establish an official CoreMark score.

## Which definition of full?

The whole-run `full` field counts active clocks with fewer than ten
positions free in the live window. The timed `roi_live_full` field
counts samples with precisely 160 positions occupied. The latter is
a pre-edge sample on every clock of the timer span. Both definitions
are useful when a partly full group can still enter. Inspect
[PackedWindow.scala](https://github.com/Ypologist/KryptoNyte/blob/636338a4535fe6aef8b4870fb1dc1e18ec56f1cf/rtl/SummitNyte/rv64gc/src/main/scala/scabook/riscv/PackedWindow.scala)
and the [meter implementation](https://github.com/Ypologist/KryptoNyte/blob/636338a4535fe6aef8b4870fb1dc1e18ec56f1cf/tests/sim/summit/confluence.cpp)
for the definitions. The [storage laboratory](https://github.com/Ypologist/KryptoNyte/blob/5395f06cb1a32e8cc795b66a5ee7781bd7ae724b/physical_design/summitnyte/STORAGE.md)
and its check_storage.py reproduce the independent storage figures in
this section. No timing data are implied by that inventory.

The Cairn10 connection CSV covers 73 emitted array instances when
weighted by their parent counts. The design-level JSON also counts
the 32 tables internal to the two CoveRound instances. Each unit
adds 65,536 bits. The storage check accounts for both sources.
