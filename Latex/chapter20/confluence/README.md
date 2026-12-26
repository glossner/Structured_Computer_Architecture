# Chapter 20 v1.35.0 • dynamic sharing in Confluence

Start with the [Crest control](../crest/README.md) and the
[fixed-width cache experiment](../terrace/README.md). Confluence
extends the eight-wide machine. Crest Twin keeps the fixed split
and its write-through sectors. Only the direct and write-back
Confluence measurements toggle the data source on the very same
two-context executable. One runnable hart still has one 128-entry
window. The second adds a second private history. This is a hardware
cost even when that context is in reset.

## Which comparison answers which question?

* At fixed width, use **Crest8** against **cold Terrace8** with the
  standalone launcher. P takes 7,487,096 and 7,573,823 timed clocks.
  The solo Confluence launcher measures 7,487,096 and 7,573,826.
* Within Confluence, use **comparison.csv** for jobs per clock. Two
  write-back P jobs take 10,473,638 clocks together, against 15,147,652
  for two successive solo runs. Each job takes about 38% longer, and the
  pair completes in 30.86% fewer clocks. Each hart can issue more than
  four in a mixed clock. The two whole-run counts are 1,442,122 and
  1,406,354. Clock periods and power remain unmeasured.
* Between Twin and Confluence, both the private storage and sharing
  policy change along with the cache. Twin P solo has a 76.9610%
  first early hit rate despite a 99.2923% hit-delivery ratio. One
  should not use the difference in their IPC to estimate cache cost.

## Reproduce and verify

Use the hardware laboratory commands linked in the chapter. No RTL
generation, ELFs or detailed traces belong in the textbook. Keep
the direct and cached signature directories distinct. Use the exact
GCC 14.2 and LLD 21.1.8 inputs from Crest, including the original
CoreMark v1.02 translation units and the CRC wrapper. Keep all 100
iterations, 2,000 bytes and the two seed sets. Rebuilding the harts
at different addresses preserves the application body. The startup
code chooses separate stacks. The last post-CRC host write becomes
a jump to the shared rendezvous. Each performance image checks
e9f5, e714, 1fd7, 8e3a and 988c. Each validation image checks
18f2, e3c1, 0747, 8d84 and 844d. No scores are submitted.

* For each successful invocation of duet.py keep the output directory
  under RUNS named MODE-N-CASE. MODE is static, direct or cached,
  N is 1 or 2, CASE is gzu or gzu-validation. Record a single zero
  in pass.rc only after the simulator, Spike and the stream checker
  return success. IMAGES is the parent of both unmodified source
  builds. The collector hashes them and each paired launcher.
* For each directed case run confluence.py with --case followed by
  burst, lend, mixed, cancel or races, and RUNS/CASE as the output
  directory. Record successful exits in pass.rc as above. Use the
  four-schedule outcomes.csv from litmus.py for litmus.csv.
* From this directory, the following compares the rerun with the
  published counts. The validator also consumes the earlier fixed
  controls by their recorded hashes. To regenerate comparison.csv
  and panels.tex from reviewed CSVs, run report.py with --write.

~~~sh
python3 -B collect.py "$RUNS" "$IMAGES" "$COMPARE"
python3 -B probes.py "$RUNS" "$COMPARE"
for ledger in groups threads demand probes; do
    cmp "$ledger.csv" "$COMPARE/$ledger.csv"
done
cmp litmus.csv "$RUNS/litmus/outcomes.csv"
python3 -B report.py
python3 -B -m unittest discover -s . -v
python3 -B ../validate.py --herd "$LITMUS/model-results/herd.logs"
~~~

## Reading the ledgers

* **groups.csv** carries the solo source and launcher SHA-256, the
  timed work and makespan, then whole-run counters. The two elements
  of issue and retired include the launcher and any polling. Keeping
  a peer in a polling loop does not earn more timed instructions.
  A blank field means the corresponding design has no such meter.
* **threads.csv** contains the per-hart application boundaries. Compute
  the number timed as end minus begin in the reference stream and
  the cycles as last minus first plus one on the RTL. The 34,373,573
  and 34,367,268 body events are the performance and validation
  applications compared to separate reference streams. The timed
  intervals contain 34,359,338 and 34,352,963 of those events.
  The full histogram of issues (including retries) and the histogram
  of commits each have bins zero through eight. Rows is the sum of
  live ROB occupancies sampled across all run clocks. NoCommit bins
  are exclusive on each hart. They classify the local head when
  nothing retired. They do not prove what caused it to wait.
* **comparison.csv** derives the elapsed clocks, instruction rates
  and paired speedup. For N jobs, divide N times the matching solo
  clocks by the span of their timers. Slowdown divides the individual
  clocks by that same solo reference. Fairness is the smaller normalized
  progress rate divided by the larger. Skew is the difference in
  individual elapsed clocks. Both jobs have identical work. These
  statistics describe this pair and give no general starvation bound.
* **demand.csv** distinguishes the first actual lookup for each
  allocation and phase from all routed lookups including retries.
  Use tagHit divided by first for a first-attempt rate. Counts include
  probes that are later squashed. The check phase is a separate
  validation read, including for loads that used local forwarding.
  A store lookup can happen before the entire prefix is authorized.
  A failed grant before reaching a tag has no hit or miss. Service
  divided by accepted measures inclusive clocks for completed
  requests only. The slow precise interface has no window token.
  The write-back cache totals can also contain precise-path accesses.
* **probes.csv** records ten whole-run contention, redirect and
  fault trials, including both lending directions. The numerator for
  mixedAbove4 requires a peer grant on the same clock. Check the core
  and per-hart bins separately. The collector also checks the zero-wait
  race against both the early observation and the retired instructions.
  The 23-instruction counter fixture
  independently verifies hits, misses, retries, latency and rereads.
* **litmus.csv** records 144 RTL outcomes and 36 Spike outcomes.
  Supply the model log to check set membership. The older spatial
  test and the pair of private-cache cores represent distinct machines.

The independent reference set, ELF signature checks, short directed
tests and previously measured Linux control answer different questions.
The shared fast path has no new OS performance, synthesis or routed
frequency claim. No release pin changes.

## Background

NVIDIA's [spatial multithreading description](https://docs.nvidia.com/dccpu/vera-perf-tuning-guide/vera-cpu-and-superchip.html#spatial-multithreading-mode)
distinguishes a long WFI transition from operation with two active
threads. Raasch and Reinhardt's [resource partitioning study](https://course.ece.cmu.edu/~ece742/f12/lib/exe/fetch.php?media=raasch_resourcepartsmt03.pdf)
motivates considering the cost of partitioning storage separately
from the cost of reserving execution bandwidth.

## Implementation record

[CPU PR 123](https://github.com/Ypologist/KryptoNyte/pull/123) starts at
the [verified Terrace tree](https://github.com/Ypologist/KryptoNyte/commit/b75243778658a07f65caa3131c713520ed03cd44).
The [public test recipe](https://github.com/Ypologist/KryptoNyte/blob/b52642faab58827416598691ceecf24c6e501ced/tests/sim/summit/CONFLUENCE.md)
includes the exact build commands.

| Revision | Change |
| --- | --- |
| [2177395](https://github.com/Ypologist/KryptoNyte/commit/21773952c0070ca9bdba9aa52a67e344ffc3556a) | Distinguish the first tag query, retries, revalidation and invalidated sectors on Twin. |
| [41455c1](https://github.com/Ypologist/KryptoNyte/commit/41455c150a928cd731aa08ebe3b4d4afa072e655) | Share the eight fast slots and limit class demand, route by hart and ROB tag, replay loads after peer writes. |
| [dd83ba5](https://github.com/Ypologist/KryptoNyte/commit/dd83ba501c309e8623c77ebf0d92eeb2d32e20f6) | Use direct RAM or one physical Terrace hierarchy on the same Confluence executable. |
| [b8dd863](https://github.com/Ypologist/KryptoNyte/commit/b8dd8639d8c5e83f8ce1786003b54bbea8184cc3) | Guard fixed-latency cancellation history at elaboration and terminate the static summary line. |
| [672dc30](https://github.com/Ypologist/KryptoNyte/commit/672dc306e9d1f192cfa425a316d9c36fa72796fb), [df6ba49](https://github.com/Ypologist/KryptoNyte/commit/df6ba499aacacab8420c21a13ab7eaa0b53a0148), [380f544](https://github.com/Ypologist/KryptoNyte/commit/380f544870b89494db43982aafacfa5dfea3cd83) | Check both lending directions, private flags, word invalidation, same-value writes, cancellation, retirement streams and counter denominators. |
| [b52642f](https://github.com/Ypologist/KryptoNyte/commit/b52642faab58827416598691ceecf24c6e501ced) | Isolate the shared prefix and restore the old order of elaboration in standalone configurations. |

The long runs used the observation build from 2177395 and the shared
driver from dd83ba5. An intermediate shared-credit calculation also
reordered logic in the legacy generated windows. The final design confines
it to the shared path. Compare b52642f against nine previous generated
configurations and against both metered tops and Terrace. Only assertion
diagnostic source line numbers may differ. A separate clean build
reproduced the directed retirement files byte for byte. Source line breaks
in logs have no bearing on counter values. No waveform or generated HDL
is part of this evidence directory.

## Tested integration

KryptoNyte merged this lab at
[8cd1b6c](https://github.com/Ypologist/KryptoNyte/commit/8cd1b6ca3fc9b0bf66937dca36acb775cbffa82c).
Its tree matches the reviewed b52642f head. The direct control
matched 1,272 architectural reference signatures at each of two
wait bounds, 0 and 5. The cached control matched a separate 159
at both bounds. These are 2,544 and 318 comparisons respectively.
The two sets differ in coverage. The 12 GU100 runs compared 18
per-hart payloads, including their CRC checks. The standalone Crest
and protected Linux results retain their original source revisions.
