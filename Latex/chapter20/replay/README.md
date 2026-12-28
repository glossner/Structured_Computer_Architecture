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
