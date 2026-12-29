# Grove8 conditional prediction

The CPU study starts at [Grove8](https://github.com/Ypologist/KryptoNyte/tree/c7d44314f3acde4f95391d1f77afb5754a769826). See the [integrated reference](https://github.com/Ypologist/KryptoNyte/blob/72c0b5c47fdbe5adc2bc8bc1d1d9ac787d9bf20e/tests/sim/summit/GROVE.md) for build commands and the fixed-mode contract. The underlying [Fold8](../fold/README.md) and [Relay8](../relay/README.md) controls remain here. The manuscript links the prediction example in Chapter 16 with measurements in Chapter 20.

## Data and assumptions

- The original GU100 performance and validation jobs use the same bare-metal RV64GC binaries, one active hart, shared eight-slot execution and Terrace write-back service. Start each job cold. Preserve all 100 iterations. The first timer PC is 0x800016f4 and the second is 0x800016fa. The harness uses dynamic indices to count events within the original span. The CRC and complete Spike stream are required in addition to the count.
- The 16 replay rows in model.csv come from workloads/grove-model.sh at the measured revision. They use immediate training and the committed PC stream. The two binaries have 794 static conditionals each. No conditional branches to the following instruction. Hence next-PC inference has no ambiguity for these images. Compressed branches are included. The replay supplies no IPC or clock prediction.
- Each directory in timed has outputs of a successful duet.py job and reference processes. Only after a successful exit, record zero in pass.rc. Local-0, local-1 and local-2 correspond to the original local direction, TAGE and TAGE-SC. Their SUMMIT_RELAY and SUMMIT_FOLD settings are both zero. Select the tagged policy with the smaller sum of both timed clock counts. Use it again with Relay 2 and Fold 3 in the cumulative directory. Directory names are lower case, as shown in collect.py.
- The groups and threads tables retain both whole-job and timed counters. The field named policy is the Relay switch. Mask is the Fold switch. The grove column is the direction predictor. The timed table carries only branch counts selected by the timer's retirement mask. Training and repair pulses belong to whole clocks and are deliberately omitted from timed.csv. A predictor's shadow sees the same fetch and training decisions as the predictor in that execution.
- The 24 directed trials use grove.py with direct or cached service, waits 0 and 5, both resource switches all off or all on, and three direction policies. Hash each ELF and the complete ordered trace excluding only cycle number. A negative fixture showed why next-PC inference alone fails on branches targeting their own successor.
- The seven short cold whole-program trials have separate results in cold.csv. The single-invocation program is never combined with the timed GU100 counts. Tests use the original code and Spike output for both programs. The litmus ledger contains 36 reference outcomes and 144 two-hart schedules, tested separately with Relay 3, Fold 3, Grove 2. Model membership is checked against the supplied herd log. This is a sample of allowed behaviors.

## Check the branch count as well as the trace

The [repeated build](../replay/README.md) at `c7d4431` gave the
same [24 directed rows](directed.csv), including all 488 conditions
and 159 taken outcomes per run. For a fresh comparison use
`tests/sim/summit/grove.py` with the four combinations above.
Retain the files from the four memory and shortcut combinations
under `direct-0`, `direct-3`, `cached-0` and `cached-3`. Set `QA`
to their parent directory. From `Latex/chapter20/grove` run

~~~sh
python3 -B - "$QA" <<'PY'
from pathlib import Path
from collect import directed, save
import sys
root = Path(sys.argv[1])
save(root, "directed", list(directed(root)))
PY
cmp "$QA/directed.csv" directed.csv
~~~

The two generator file lists were identical. Both Verilator
dependency records (`VConfluence__verFiles.dat`) name the
116-bit queue and snapshot modules. Two obsolete 115-bit files
in the original output directory appear in neither build's inputs.
The 95 Grove and 18 Terrace RTL files in the fresh build match
the originals after removing the firtool version line. Compare
the compiler input list before treating a directory count as
evidence of a hardware change.

## Regeneration

Use a new output directory. The collector expects the same original FU and memory controls, all completed checks and the input tree used by duet.py. The relay and fold sections describe the inherited references. Use direct-0, direct-3, cached-0 and cached-3 under QA. FIR files use relay-fold-grove.log as their names. Pilot folders hold rtl.log and the executable/input hashes and switches in config.

~~~sh
cd Latex/chapter20
python3 -B grove/collect.py --qa "$QA" --fir "$FIR" --pilot "$PILOT" \
    --verified "$VERIFIED" --model "$MODEL" --timed "$TIMED" --images "$IMAGES" --out "$OUT"
for k in directed cold model groups threads demand timed; do
    cmp "grove/$k.csv" "$OUT/$k.csv"
done
python3 -B grove/report.py
python3 -B -m unittest discover -s grove -v
python3 -B validate.py --herd "$HERD"
python3 -B ../lineage/generate.py --check
~~~

Run report.py with --write only to regenerate the derived tables after verifying the input records. The public tables contain numeric observations, program hashes and ordered PC and result hashes. The benchmark sources, executables and raw retirement traces stay outside the textbook.

For the two cumulative jobs, run the same scripts with SUMMIT_GROVE=1, SUMMIT_RELAY=2 and SUMMIT_FOLD=3. Compare the branch effect to the earlier Fold8 store-name controls and the joint effect of naming and folding to plain TAGE in the current table. These answer different questions. Only the common setup of each difference belongs in the reference column.
