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
   W160 and W320 use the wide-system build with presets `small`
   and `wide`. Check the per-program cycle counts as well as the
   totals. The hardware changes the result storage along with the
   reorder window. `window_rows.tex` uses only repeat maps whose
   unrestricted and register limits coincide.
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
