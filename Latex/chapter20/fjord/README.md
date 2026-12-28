# Reproduce the scalar floating-point memory comparison

Use the [Fjord10 lab](https://github.com/Ypologist/KryptoNyte/blob/d56d3d44a1ec521a099a4c2d6a820ae7e1481e1e/tests/sim/summit/fjord_ports.py)
and [RTL change](https://github.com/Ypologist/KryptoNyte/commit/d249fcf48a17ebedf5b0ec4b2920fb35bf249267)
with the [Harbor10 control](https://github.com/Ypologist/KryptoNyte/commit/617f68c49292d3680aa2a6f8c1a78a9e73b9f4f9).
The tests and their lab README describe the Spike inputs and replay
policy. A first test used FMV.X.H, which the selected half subset
does not implement. The corrected guest uses FMV.X.D to read all
64 bits, including the NaN box. This is a data-movement test.

## Boundaries

Use the cold, one-hart, unprefetched Terrace settings from the
[paired image study](../suite/README.md). Keep Grove 1, Fold 3,
Weave 1, late addend 1, live route and Relay, Brook and Tide off.
Both cores have 160 window entries, a 160 unfinished limit,
96 load and 64 store credits. The same Spike stream identifies
each whole image. `transfers.csv` records the reference scan.
Count both compressed double forms and standard H, S, D transfers.
The shared memory opcodes also encode vector transfers with
different width fields, which the scan excludes.

`whole.csv` records all five positive cases and two negative controls.
The occupancy and idle observations use the definitions of the
preceding study. An inactive window can be serving a serialized
instruction. `wide_loads` and `wide_stores` count only successful
retirements in the main window. A dash denotes a missing monitor.
Forwarding and replay happen at other boundaries and need not
count unique instructions.

`harbor.csv` and `fjord.csv` report the independent transfer guest
for one or two harts and three memory modes. Trace acceptance is
measured where the packed RTL connects to its simulation memory.
The guest uses disjoint data per hart. Compare payloads before the
barrier, since the synchronization loop can take a different number
of iterations across designs.

## Isolated open regions

The Phoronix Test Suite v10.8.6 snapshot was
[30d8c85](https://github.com/phoronix-test-suite/phoronix-test-suite/tree/30d8c85fe95db91ac830f4cfebf80e1716983578).
The guest takes one bounded operation from each source below.
The original host implementation supplies an expected byte array
and each RV64 guest checks it before publishing success.

| Label | Profile and code | Fixed operation |
|---|---|---|
| WEBP | webp-1.4.0, libwebp 1.4.0 | 128 four-by-four forward transforms on two 64 by 32 byte planes |
| FIXED | encode-flac-1.9.0, FLAC 1.5.0 | Order-two fixed predictor, 4,096 residuals |
| LPC | same FLAC profile | Eight coefficients, shift six, 4,096 residuals |
| SOR | scimark2-1.3.2 | Seed 101010, two 32 by 32 sweeps, relaxation 1.25 |
| LZ4 | compress-lz4-1.10.0, LZ4 1.10.0 | Decompress 32,768 original bytes from the snapshot COPYING file |

Host Clang 21.1.8 uses `-O2`. The RV64 guest uses the same compiler
with `-O3 -march=rv64gc -mabi=lp64d -mcmodel=medany -mno-relax
-ffreestanding -fno-builtin -ffp-contract=off -fno-strict-aliasing`,
PicoLibc and LLD. The bare-metal call starts at `roi_begin`.
Exclude the return marker `roi_end`. In `kernels.csv` the zero-based
instruction interval is half open. Retirement clock numbers include
both endpoints. The events digest omits the leading clock field.
`inputs` and `output` are the payload and expected-byte SHA-256 values.
No copyrighted benchmark packages or machine images are included.

## Check the evidence

~~~sh
python3 -B report.py
python3 -B -m unittest discover -v
~~~

The panel generator checks input identity, retirement counts,
intervals and the simultaneous transfer counters. With the original
study receipts, `python3 -B collect.py ROOT EMPTY_DIRECTORY` independently
reads the logs, recomputes the event digests and derives the intervals.
The small committed CSVs can be checked without access to the raw traces.
They are sufficient to rederive the tables. Repeating the simulations
also requires the input images and toolchain.

## Check all 22 dispatch candidates

The scan counts reference retirements. It does not infer which work
was speculative. Each directory in VERIFIED contains the original
code.elf and the corresponding Spike log named ref. Use
`python3 -B scan.py VERIFIED` beside manifest.csv and transfers.csv.
The scanner checks program and trace digests, register width encodings,
the number retired and the final success store for each image.
It stops counting at publication but hashes even the trailing polling
records. The mask for compressed instructions is specific to RV64GC.

The SciMark2 SOR input comes from the separate kernel experiment.
Its 85,587-instruction guest contains the region [271, 28212) in both
runs. The 5,523 loads and 1,800 stores decoded from that region agree
with the Fjord whole-guest floating-point counters. The separate
Embench program `st` has 88,276 retirements, 8,411 loads and
2,842 stores of this class. Its records are in `whole.csv`.
