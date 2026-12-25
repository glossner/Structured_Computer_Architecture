# The cost of hardware floating point

[Chapter 19 v1.25.0](../../04_19_4v_floating.tex) pairs five whole
Embench programs and treats a sixth, isolated kernel separately.
The [DeepNyteFp hardware](https://github.com/Ypologist/KryptoNyte/commit/544663d19f032f1750758a290c4e1cb7cb338ce1)
and [acceptance tools](https://github.com/Ypologist/KryptoNyte/tree/ecaae43750208abd36ecb7263f2873b4f8555427/tests/sim/deepfp)
merged in [KryptoNyte #100](https://github.com/Ypologist/KryptoNyte/pull/100)
at [2850f23](https://github.com/Ypologist/KryptoNyte/commit/2850f2387c207ae0b472536f61483b6eb2c71631).
The teaching snapshot is unchanged.

## Recompute the panels

```sh
python3 -B Latex/chapter19/summary.py --check
python3 -B -m unittest discover -s Latex/chapter19 -v
```

Omit `--check` to regenerate tables from the records. [fp_tables.py](../fp_tables.py)
matches the original O1/O3 images and retirement counts against
[Flow32](../products/flow/flow.csv) and the [RV32I controls](../ilp/observations.csv)
where present. [The supplement](times.csv) gives both mapped timing boundaries,
the reference and speedup per pair. Multiply each processor's total cycles
by its own period before forming a time ratio. IPC uses total retired
instructions divided by total cycles.

## What the counts mean

- [soft.csv](soft.csv) covers two optimization levels and both integer ISAs
  for 19 Embench programs, Dhrystone, the short CoreMark and the long FIR.
  The 88 histograms sum to their verified retirement counts. Original
  binary-only archives lack linked function ranges.
- [integer.csv](integer.csv) checks the ten [100-iteration CoreMark
  records](../coremark/observed.csv), including validation and repeats.
  In each half-open timer interval `[begin,end)`, count PCs in 28-byte
  scalar retirement records. Check the image digest and count helper PCs
  and major opcodes 7, 39, 67, 71, 75, 79 and 83. No FP instructions or FP
  helpers appear. In the Clang RV32I performance builds the integer multiply
  routine alone accounts for 51,157,600 instructions.
- [hardware.csv](hardware.csv) gives full runs with separate SOR interval
  fields. Compute includes OP-FP and all four fused opcodes by format.
  Division/square root and FMA are subsets. Pipeline launches include
  speculative work. [ports.csv](ports.csv) covers only kernel intervals
  of the five isolated ports. SOR alone uses floating-point helpers.
- The [helper counter](https://github.com/Ypologist/KryptoNyte/blob/ecaae43750208abd36ecb7263f2873b4f8555427/tests/sim/deepfp/helpers.py)
  joins PC frequencies to nonempty ELF function ranges. It combines exact
  aliases and charges nested ranges to the smallest first. `sf` and `df`
  include conversions to or from integers. `sf_df` counts conversions
  between single and double. `tf` includes binary128 operations and
  conversions involving that format. `imul`, `idiv` and `clz` count integer
  multiply, division or remainder, and leading-zero routines. `libm` counts
  selected math library bodies. `other` includes the application and any
  unassigned PC. Exclusive counts cannot identify every caller of a shared
  routine. The port histograms retain the earlier restricted symbol groups.
- [timing.csv](timing.csv) compares `mulflow` with `fp1`, the DeepNyteFp top.
  [provenance.json](provenance.json) records source, library, netlist,
  report and signature digests. The signature hash concatenates one
  four-byte-word-per-line RTL signature per test in sorted relative
  path order after checking equality at both waits.

## Hardware and inputs

Use the [replay guide](https://github.com/Ypologist/KryptoNyte/blob/ecaae43750208abd36ecb7263f2873b4f8555427/tests/sim/deepfp/README.md)
and the [original inputs](../ilp/inputs.csv). Clang/LLD 21.1.8,
Embench-IoT revision `0466a18e4f6b47e19598d7c6ba72916d54b68f65`,
one warmup, CPU_MHZ=1 and the 4 MiB little-endian scratchpad are common.
Use `rv32ifd_zicsr_zmmul` and ILP32D with contraction disabled, RV32IFD
Picolibc and GCC 14.2.0 multilibs. The integer controls used RV32I
libraries and ILP32. The high-word sideband handles one atomic double
transfer in place of a scalar transfer. Timing includes ABI and interface
effects.

Each Embench image must pass the native and target verifier. Compare
Spike and RTL from startup through the success mailbox. A reference-only
prelude normalizes initial floating registers before the measured PC
because the ABI prologue saves their otherwise unspecified contents.
Check the unmodified image's count and status too. Compare 13-word
architectural records including f0, flags and both halves of double
stores. Separately, 1,021 ACT3 F/D images use byte-level Spike signatures,
no-C padding in a temporary header and byte-window memory for unaligned
signatures. Directed tests cover strict alignment, injected bus faults,
disabled FP, reserved encodings, dependencies and cancellation. The 44
RV32I/Zmmul cases also check retirement order. These gates do not establish
privileged compliance or certification.

The [SciMark2 C distribution](https://math.nist.gov/scimark2/) for
`pts/scimark2-1.3.2` is external. Seed its generator with 101010, fill
a 32 by 32 array in row order, then call `SOR_execute` with relaxation
1.25 and two sweeps. Check the complete native 8,192-byte result.
Include the call and the first returned instruction. The original
Zmmul markers at `8000000c` and `80000010` move to `80000014` and
`80000018` after FP startup. The isolated adapter and external workload
sources are excluded. This supplementary case supplies no official score.

The [mapped comparison](https://github.com/Ypologist/KryptoNyte/tree/ecaae43750208abd36ecb7263f2873b4f8555427/physical_design/asap7)
uses Yosys 0.52 and OpenSTA 3.1.0 with ASAP7 RVT TT, 0.70 V, 25 °C,
2 fF output load, 50 ps input transition, zero I/O delay and an ideal
1,000 ps clock. All registers are mapped cells. No layout, interconnect,
external scratchpad timing or power is included. DeepNyteFp misses
the test period by 2,640.2654 ps. All estimates use the observed period.
