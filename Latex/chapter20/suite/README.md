# A matched 22-image comparison

The two controls are Relay8 with policy zero and
[Horizon10 with the selectable bypass](https://github.com/Ypologist/KryptoNyte/tree/3944468a0cfe577f00b043e975b9bf447d74f41c)
using mode zero (live fetch). The table compares the cumulative configurations.
It cannot assign the change to a single resource. This uses four product
starts. Do not substitute the two-start Harbor10 executable.

The [original guest manifest](../runs.csv), [Relay8](../relay/README.md)
and [Horizon10](../bypass/README.md) describe the images, reference checks
and runner. For each member run the same unmodified ELF and Spike log
through the respective simulator in a new process with no extra wait.
The ten-wide settings are

```sh
export SUMMIT_AHEAD=0 SUMMIT_BRANCHES=160 SUMMIT_BROOK=0 SUMMIT_FOLD=3
export SUMMIT_GROVE=1 SUMMIT_LATE=1 SUMMIT_LOADS=96 SUMMIT_RELAY=0
export SUMMIT_RESERVE=160 SUMMIT_STORES=64 SUMMIT_TIDE=0
export SUMMIT_WEAVE=1 SUMMIT_WINDOW=160
"$sim" --elf "$guest/code.elf" --spike "$guest/ref" --cycles 25000000 >rtl.log 2>&1
```

Record each zero exit in a sibling `pass.rc`. `collect.py` takes four
arguments. The first root holds `runs/classics/PROGRAM/0/` for Relay8.
The second holds `runs/broad/PROGRAM/` with FIR and CoreMark reused from
`runs/pilot-core-b/PROGRAM-0/`. Its `runs/broad/all.csv` manifest contains
`program,image,retired,cycles` with the SHA-256 of each input ELF in
`image`. The third argument is `../relay/classics.csv` and the last
is the destination `experiments.csv`. This optional reducer needs the
original guest runs. The tests below need only the checked-in counts.

```sh
python3 -B report.py --write
python3 -B -m unittest discover -p test_suite.py
```

`experiments.csv` has one record per program and width. A histogram
suffix is the number of events on that clock. `grant` counts issue,
including speculative execution and retries. `commit` counts retirement.
The nine counters from `inactive` through `other` partition zero-retirement
clocks by the priority of the head classification in PackedWindow.scala.
`waiting` means a pending multiply, divide or floating-point result.
No other counters should be added to this partition. Empty entries
denote instrumentation unavailable on the control. The histograms for
width eight have zero clocks in bins nine and ten.

`effects.csv` reports the signed cycle savings and the ratio of old
to new clocks for each program. `tenMeanActive` is conditional on
retiring at least one instruction. The older policy-zero comparison
is checked against the Relay8 measurements before generating any table.

## Hold width fixed on graph kernels

The last comparison uses two different ten-wide configurations with
Grove 1, no value prediction and no Brook prefetch. Reach10 uses
Fold 0. Harbor10 uses Fold 3, Weave and the wide window, with Tide
and the route queue disabled. Use the earlier Brook guest definitions
for BFS from source 0 on 256 and 2,048 vertices. The third image
contains the original Dijkstra function in
[LLVM's MiBench example](https://github.com/llvm/llvm-test-suite/tree/3459fcc92182642b087a0c224654e4094fe8cc31/MultiSource/Benchmarks/MiBench/network-dijkstra).
Keep the matrix in input.dat, SHA-256
2a88640108ad1917fec66a51ec5bef564d9c8f14ae23137fe67bf042142841de.
The host output was checked against the upstream text. The bare-metal
driver supplies the matrix from memory, a local allocator and character
checks for output. It executes the first complete query only. Its
interval includes the call, the path and the check of its characters.
The RTL comparison covers one query, not all 100 native queries.
The compiler was Clang 21.1.8 at -O3, RV64GC, LP64D, medany, no link
relaxation or builtin substitutions. The RV64 region ELF digest is in
paths.csv.

The a and b columns are zero-based instruction offsets for the
half-open interval. First and last are inclusive retirement cycles.
Stream hashes exclude the cycle stamp but include the architectural
events through publication. RTL was checked against the corresponding
Spike log on every run. paths.py checks the input, stream and reference
digests for equality within each pair and regenerates the clock table.

## Close the loop on the branch predictor

Run the identical Dijkstra image with SUMMIT_GROVE set to 0, 1
and 2. Every other configuration line, the Verilated executable,
starting state and memory policy must match for the Harbor runs.
Compare the SHA-256 of the complete retirement stream without
timestamps. The four rows in direction.csv report the original
two designs and the two additional directions on Harbor10.
Run direction.py to regenerate or check the table.

The counters refer to the complete guest with timed=0, including
setup. Wrong counts just the selected policy. The localWrong,
tageWrong and scWrong alternatives come from the actual lookup
context of the same execution. The statistical corrector can
both fix and introduce errors. Check that scWrong equals
tageWrong minus fixed plus harmed. The retirement telemetry in
PackedWindow.scala counts one training edge if any conditional
retires. PackedSupply.scala selects its oldest eligible writer.
In Grove.scala the tagged history lengths are 4, 12, 36 and 108.
No counter here describes a proprietary predictor.

## Full timed CoreMark intervals

`products.csv` compares `rapids10` and `rapids10x4` from the
[same source revision](https://github.com/Ypologist/KryptoNyte/tree/7393be94e44f54e9a75833ea8c39a56012ffc076/tests/sim/summit).
Use the [Rapids10 build](../rapids/README.md) with the metered Terrace
hierarchy. Run `duet.py` with `--harts 1` and the same `gzu` and
`gzu-validation` images used in [Tide10](../tide/README.md).
Set `TERRACE_GU=1`, `SUMMIT_LATE=1`, `SUMMIT_WEAVE=1`,
`SUMMIT_FOLD=3` and `SUMMIT_GROVE=1`. Set `SUMMIT_RELAY`,
`SUMMIT_BROOK` and `SUMMIT_TIDE` to zero. Use the default 160 live,
unfinished and branch credits, 96 load and 64 store credits. Both
settings share the two division lanes. This pair precedes Horizon10.

`gu` and `linked` identify the input and linked guest. `crc` holds
the five hexadecimal checks in order. `first` and `last` are inclusive.
`timed` and `clocks` give the numerator and denominator of architectural
IPC. `whole_retired` and `whole` include the surrounding code.
The branch columns count conditional branches and direction errors
in the timed region. `products.py` checks the image pairings, work,
endpoints, ratios, checksums and regenerated table. These are individual
deterministic simulation observations. There is no measured frequency.
