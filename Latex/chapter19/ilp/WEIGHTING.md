# Workload weighting and CoreMark counters

[Chapter 19, v1.22.0](../../04_19_4s_weighting.tex) compares rates for
different mixes of work. Run these checks from the book root with
Python 3.11 or newer. They need only the committed measurements.

```sh
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

[weighting_tables.py](../weighting_tables.py) checks the input cohorts and
joins binary hashes, retirement hashes and instruction counts. It renders
[weighting.tex](weighting.tex). The original 22-image Tag set includes a
binary DSP example. Exclude it for the 21 matched source programs. Exclude
Dhrystone and CoreMark too for Embench-IoT 1.0. The separate FIR diagnostic
in [Flow32's log](../products/flow/flow.csv) never enters those cohorts.
[Tag](../throughput/suite.csv) and Flow32 have different pipelines and ISA
builds. Each per-program IPC uses the entire interval from entry through
the completion store. Total IPC divides total instructions by total cycles.
The geometric mean gives each program equal weight in log space.

## Recover the Embench table

The [original study](README.md) specifies sources, tools, repeat counts,
entry point and leader rules. Use Embench commit
[0466a18](https://github.com/embench/embench-iot/tree/0466a18e4f6b47e19598d7c6ba72916d54b68f65).
Use the [matched product build and replay](https://github.com/Ypologist/KryptoNyte/blob/7ba05d870f50da8f67d5b51426970c86813d23da/tests/sim/issue_study/d7mul/README.md)
for RV32I_Zmmul. Supply the two O1 ELFs and their respective architectural
retirements per program. No test sources, binaries or raw traces are
distributed with this supplement.

Use Python with pyelftools, a C++17 compiler and LLVM 21.1.8 on a
little-endian host. Point `ILP` at this directory and `W` at temporary
storage outside the repository. The rescan takes files or symlinks named
`$W/inputs/<isa>/<name>/code.elf` and `rtl.raw`. Use `rv32i` and
`rv32i_zmmul` for the two ISA directories and the names in
[embench.csv](embench.csv). The 28-byte records are little-endian words
for PC, instruction, destination, value, address, byte mask and store data.
The original RV32I streams came from the D7 study and the product
streams from the shared multiplier study. Both match their respective
Tag and Flow32 retirement digests.

```sh
cd "$ILP"
c++ -std=c++17 -O3 ilp.cpp -o "$W/ilp"
python3 -B test_schedule.py "$W/ilp"
python3 -B rescan.py "$W/ilp" "$W/inputs" > "$W/embench.csv"
cmp embench.csv "$W/embench.csv"
```

[image.py](image.py) checks the linked words. Only the Zmmul pass
admits the four product encodings. [ilp.cpp](ilp.cpp) uses the same
two-source register dependencies for those instructions as for other
register-register arithmetic. The `s` prefix means linked code and `d`
means the actual path. Sum `words` and `blocks` separately before division.
For instructions per greedy group, divide total words by the sum of the
four `ren4g1` through `ren4g4` group counts. Their occupancies times
their counts must reconstruct the instruction total. Each group stays in
one block, respects RAW dependencies and admits at most one load or store.
The grouping neither searches for an optimum nor measures RTL cycles.

| ISA | Linked words | Blocks | Groups | Retired | Visits | Groups on path | Unit cycles | Four-cycle results, cycles |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RV32I | 51,565 | 11,822 | 33,757 | 235,907,055 | 85,514,585 | 167,385,540 | 61,209,948 | 148,911,759 |
| RV32I_Zmmul | 49,559 | 11,425 | 32,702 | 142,258,321 | 42,904,598 | 94,271,278 | 36,948,010 | 92,282,326 |

For `w4n32` and `latFour`, divide total retirements by the corresponding
modeled cycles. Both use a 32-entry, four-wide schedule, in-order retirement,
true register edges and exact conflicting byte accesses across the known
path. Multiple independent accesses may issue together. The `onePort`
experiment in the earlier study is separate. Latency is uniformly one
or four clocks. Neither model attempts to reproduce a particular bypass,
redirect, memory system or product pipeline.

## Rebuild the six CoreMark 1.0 images

Use a separate checkout of [KryptoNyte 7ba05d8](https://github.com/Ypologist/KryptoNyte/tree/7ba05d870f50da8f67d5b51426970c86813d23da)
with its [conformance environment](https://github.com/Ypologist/KryptoNyte/blob/7ba05d870f50da8f67d5b51426970c86813d23da/INSTALL.md).
Set `K` to that checkout, `ORIGINAL` to the authorized source archive
containing `bench.ld` and `coremark/`, and `ILP` and `W` as above. Use
absolute paths. Keep scratch files outside the source trees. Use the
[original fixed flags and U settings](README.md) with Clang and LLD
21.1.8, ILP32, `-march=rv32i` on Tag and `-march=rv32i_zmmul` on Flow32.
Neither build enables hardware divide.

```sh
export ORIGINAL W SIM="$K/tests/sim"
mkdir -p "$W"
(cd "$K" && bash tests/sim/check_window.sh tag && bash tests/sim/check_window.sh mulflow)
cd "$ILP"
python3 -B coremark.py > "$W/coremark.log"
cmp coremark.csv "$W/coremark.csv"
```

[coremark.py](coremark.py) uses the CoreMark and linker hashes in
[inputs.csv](inputs.csv), the integrated simulator sources identified in
the script, and the existing [build function](replay.py). The CoreMark port
supplies its own entry point. It does not use the Embench startup file.
The script records local generated RTL and simulator hashes. It checks
the ELF, every retired instruction and architectural effect against
Spike 1.1.1-dev, and the store of 1 to `0x80040000`. Spike adds `Zicclsm`
for the scratchpad access policy. The independent short runs use the
same zero-initialized 4 MiB memory and no added wait cycles.

A successful mailbox alone misses CRC errors. For this source revision,
`ee_printf` is silent. At each call the replay reads the format pointer
from `a0` and the arguments from `a1` and `a2`. It checks 666 bytes per
algorithm, one iteration, and all five [CRC fields](coremark.csv) for the
2K performance seeds. These runs fail the minimum duration rule and give
no reportable CoreMark score. U is the `runtime` trial, with the following
flags replacing O3.

```text
-O3 -funroll-loops -mllvm -unroll-threshold=1000 -mllvm -unroll-partial-threshold=300 -mllvm -unroll-allow-partial -mllvm -unroll-runtime
```

The new trials keep the two 32-entry designs unchanged. Use their own
ASAP7 RVT TT, 0.70 V, 25 °C, 2 fF mapped setup periods.
[Tag](../throughput/timing.csv) has 679.4829 ps register-to-register and
overall. [Flow32](../products/flow/timing.csv) has 676.1512 ps
register-to-register and 680.686 ps overall. The chapter estimates
microseconds as cycles times the register-to-register period in ps
divided by one million. No placement or silicon frequency is implied.
The U experiment covers CoreMark only.

## Read the reported intervals

* [Bao, RISC-V Summit 2021, slide 18](https://talks-pubs.xiangshan.cc/slides/20211206-RISC-V-Summit-Yungang-Bao-XiangShan.pdf#page=18)
  gives 31,217,108 guest instructions and 12,979,299 cycles in the
  Nanhu simulation. The quoted IPC is 2.405146.
* [XiangShan team, APPT 2025, slide 19](https://tutorial.xiangshan.cc/appt25/slides/20250714-4-APPT25-4-Dev-Tools.pdf#page=19)
  shows a one-iteration RV64 Difftest run at `c8bbd5c6ac`. The IPC line
  uses 379,235 instructions and 253,872 cycles. The separate guest
  counter of 253,877 has a different definition.
* [Nuclei Linux SDK issue 26](https://github.com/Nuclei-Software/nuclei-linux-sdk/issues/26)
  gives 954,003,159 retired and 743,016,938 cycles in the user interval.
  The wider Linux `perf stat` sample has its own numerator and denominator.
* [Itoh and Kadomoto, preprint, pp. 3–4](https://arxiv.org/pdf/2610.39570#page=3)
  define IPC from the simulated interval for the same design and firmware
  as the board test. Section IV-A continues across the page break. It
  reports 1.60 IPC for the final design. Table II gives 5.61 CoreMark/MHz.

Use each source's interval as presented. These examples vary in software,
instruction set, iteration count and implementation.
