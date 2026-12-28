# Rebuild the four earlier multiplier controls

Use this laboratory only for the **legacy** part of
[the scalar Zmmul experiment](../../scalar_zmmul/README.md).
The original hardware commit is
[0023171](https://github.com/Ypologist/KryptoNyte/tree/0023171fbbd33b09d96406afdda796a14cf42303).
Run on Linux with Python 3.12 or later, the [matched tools](../README.md),
the historical sv2v 0.0.13 and the original RISCOF setup. Keep the original
checkout and previous results. The conformance scripts regenerate output
files that were tracked in this older tree.

Set `REPO` to the local KryptoNyte repository, `K` to a fresh absolute
directory without spaces and `LAB` to this directory. Set `SBT_HOME` to the
2.1.4 distribution. Put the real sv2v, firtool and Yosys first on PATH
before saving their absolute paths. Use the same compiler, Spike,
`RISCV_ARCH_TEST_ROOT` and `RISCV_PLUGIN_ROOT` as the first experiment.
Start a fresh shell for this laboratory.

~~~bash
set -eo pipefail
python3 -B "$LAB/prepare.py" "$REPO" "$K"
export K SBT_HOME
export REAL_SV2V="$(command -v sv2v)"
export FIRTOOL_PATH="$(command -v firtool)"
export CHISEL_FIRTOOL_PATH="$(dirname "$FIRTOOL_PATH")"
export YOSYS_PATH="$(command -v yosys)"
export SV2V_PATH="$LAB/sv2v" KRYPTONYTE_REPO_ROOT="$K"
export PATH="$LAB:$SBT_HOME/bin:$PATH"
cd "$K"
sha256sum -c --quiet inputs.sha256
(cd rtl && sbt 'tetraNyteZmmul/testOnly *CacheZmmulSpec')
(cd rtl && sbt 'octoNyteZmmul/testOnly *CacheZmmulSpec')
for core in zeronyte-zmmul zeronyte-zmmul-cache tetranyte-zmmul octonyte-zmmul
do
    bash tests/run_riscv_conformance_tests.sh --processor "$core"
done
python3 -B tests/sim/check_legacy_zmmul.py "$K/legacy" zero cache tetra octo
sha256sum -c --quiet inputs.sha256
~~~

## What changed at the build boundary?

* The exporter checks the previous and new multi-project build hashes.
  The project uses Chisel 7.17.0 with its matching compiler plugin.
  The sbt 2 build evaluator needs Scala 3 argument splices and an explicit
  uncached boundary for the generator tasks that write files. The hardware
  source remains Scala 2.13.18.
* The original driver accepts the path to the firtool executable. Chisel
  expects its parent directory for the JVM property. Passing the executable
  to both asks the runtime to open `firtool/firtool`.
* The [sbt launcher](sbt) adds the generator's existing output option
  for co-simulation so its fork writes to `rtl/generators/generated_sim`.
  This preserves the old directory layout when the fork starts in `rtl`.
* Current firtool can put multiple verification files in a single output.
  Without an include directory sv2v stops at the first missing layer.
  The [conversion launcher](sv2v) makes the exact embedded file bodies
  available to sv2v in a temporary directory and passes the complete
  original file. It rejects duplicate filenames, missing includes and
  unrecognized segments. It does not remove the verification code.

The RTL in `verilog_hierarchical_timed` supplies a simulation build.
For the separate ASAP7 comparison, follow the original mapping recipe on
`verilog_hierarchical`, before the archived flow's own synthesis.
Record the SHA-256 of each generated input. Remap the original input
with the same new tools as a second control when it is available. A new
generator can change the circuit representation even when the signatures
agree. A signature comparison alone cannot establish equivalence for all
inputs.

## Preserve image identity

The source rebuild and the exact-file replay are distinct checks. The
three rebuilt ELFs have a different temporary object name in an ELF
`STT_FILE` symbol. Both loadable segments and the Spike instruction
sequences matched for each pair. For the measurements we ran the original
files again, including the new Spike checks. All 42 rows matched
[legacy.csv](../../scalar_zmmul/legacy.csv) byte for byte.
If only the source is available, label the run a rebuild and compare
the loadable segments, prefix sums, signature and cycles separately.
Do not change the recorded hashes to make a rebuild pass.

[Maps](maps.csv) pairs the regenerated input (`fresh`) and the original
generated Verilog (`fixed`), both mapped with the matched tools.
`cases` and `case_digest` describe the **RTL adapter**, including when a
subsequent map fails. The count is the number of signatures. The digest
covers the sorted JSON object mapping each relative test path to the
SHA-256 values of the DUT ELF and matching signature, with two spaces
of indentation and a trailing newline. `diagnostics` hashes the original
42-row CSV. For each top use a separate directory containing just
`TOP.sv`, the unmodified `TOP.v` with its suffix changed. The input hash
is the SHA-256 of the file produced by `sha256sum *.sv` in that directory.
Use the [port-aware mapping checker](https://github.com/Ypologist/KryptoNyte/blob/e24000aa3ee59c4c15b478d7870854626c78c621/physical_design/asap7/replay_point.py)
with a new output name and the exact input digest for each run. With
`ASAP7_OUT`, `ASAP7_LIB` and `ASAP7_ABC` set per the matched lab, run

~~~bash
python3 -B "$PD/replay_point.py" "$NAME" "$TOP" "$INPUT" \
    --sha256 "$MANIFEST_SHA256" --lef "$LEF"
~~~

The [derived times](times.csv) use nanoseconds and show the full
single-active-context matrix. Rebuild them from `Latex/chapter19` with
`python3 -B replay_tables.py`. Use `--check` to compare without writing.
The rejected map has no time estimate. Its raw period, inventory and
paths remain in `maps.csv` so that the diagnosis can be repeated.

## Recheck the cached ZeroNyte netlist

The [observations](postmap.csv) identify each tested netlist, ELF,
reference, observed signature, log and cycle count. For each of the three
maps set `NET` to its absolute `netlist.v` path, `STAGE` to `original`,
`fixed` or `fresh` and `WORK` to a separate new directory without spaces.
Set `DIAGNOSTICS` to the directory with the archived `test.elf` and fresh
Spike signature `spike.sig` in each named fixture subdirectory.
No benchmark images or generated gates are distributed here.

~~~bash
set -eo pipefail
TOP=ZeroNyteRV32IZmmulCoreWithCache
V=VZeroNyteRV32ICoreWithCache
S="$K/tests/sim"
mkdir "$WORK"
cd "$WORK"
yosys -QT -p "
  read_liberty -ignore_miss_dir -ignore_miss_func -ignore_miss_data_latch $ASAP7_LIB
  read_verilog $NET
  hierarchy -check -top $TOP
  flatten
  opt_clean -purge
  check -assert
  stat
  write_verilog -noattr $WORK/logic.v
"
verilator -cc "$WORK/logic.v" --top-module "$TOP" --prefix "$V" \
    --Mdir "$WORK/obj" --timescale-override 1ns/1ns --trace \
    --Wno-UNOPTFLAT --build -j 2 -CFLAGS "-O2 -std=c++17" -LDFLAGS "-O2" \
    --exe "$S/zeronyte_cache_sim.cpp" "$S/elf_loader.cpp" "$S/memory.cpp"
python3 -B "$LAB/check_gate.py" "$STAGE" "$NET" "$WORK/obj/$V" "$DIAGNOSTICS" \
    "$K/tests/output/conformance/zeronyte-zmmul-cache" "$WORK/run"
~~~

The two working maps each reproduced 47 complete logs. For `fixed`
the checker requires the simulator's timeout exit, the recorded 2,000
cycles and absence of a signature for each diagnostic. No architectural
suite score is assigned to that netlist. This experiment simulates
Liberty logic at zero delay with the immediate-response driver. It checks
neither a memory miss protocol nor operation at a specified frequency.
