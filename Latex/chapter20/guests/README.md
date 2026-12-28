# Single-hart comparisons

## Two policies on 22 complete programs

Use the Cairn10 executable from the [GU100 lab](../intervals/README.md). Use the original
[whole workloads](../suite/README.md) with the image and Spike hashes
in [the manifest](../fjord/manifest.csv). In INPUTS, each program
has a subdirectory with `code.elf` and `ref`. WHOLE is a separate log
directory. This single-hart comparison starts a fresh simulator for
every case and counts setup and termination too. The short CoreMark
guest belongs to this comparison only.

~~~sh
set -e
python3 -B run_whole.py "$BIN" "$INPUTS" "$WHOLE"
python3 -B scan.py "$WHOLE" "$INPUTS" > "$WHOLE/checked.csv"
cmp "$WHOLE/checked.csv" whole.csv
python3 -B report.py
python3 -B steps.py
python3 -B -m unittest discover -v
~~~

The runner rechecks each completed directory and refuses an
incomplete one. Preserve a failed run before retrying in a fresh
directory. All executions use the same Cairn10 simulator, plain
TAGE and normal cache delays. The two original functional CoreMark
and FIR runs per policy can be reused if the recorded configuration
and the complete logs match. The training policy is the only switch.
The `scWrong`, `fixed` and `harmed` fields describe the shadow
corrector on this predictor's history. They cannot predict how a
different active predictor changes the execution. The suite reports
the ratio of sums and the geometric mean of the individual IPCs.
Use the CSV files here to recompute the numbers without a simulator.
They contain counts and checksums, with no workload sources or binaries.

## Cumulative CoreMark controls

`steps.py` reads the earlier experiments directly.
It accepts only one-hart rows that match both the GU input and
the linked one-hart image for the selected seed set. The timer
encloses 100 iterations in every row. The table excludes short
functional runs, multi-hart results and Linux. Give `report.py`
and `steps.py` the option `--write` to regenerate the two TeX tables.
All steps can be checked using the archived counts alone.
