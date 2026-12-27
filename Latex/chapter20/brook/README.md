# Brook10 lab

Use [the Brook10 simulator instructions](https://github.com/Ypologist/KryptoNyte/blob/ebb30995d8caa704e3a720cf386c1963a6a8e3eb/tests/sim/summit/BROOK.md)
and [the serial graph driver](https://github.com/Ypologist/KryptoNyte/tree/ebb30995d8caa704e3a720cf386c1963a6a8e3eb/tests/sim/summit/workloads/gapbs).
The implementation teaches one possible array-indirection rule. The
[Vera whitepaper](https://dam-cdn.nvd.orangelogic.com/AssetLink/lptf1ea6nbw67y10wro347r4a3biqt0w.pdf)
describes the motivation on pages 13 and 14. The particular table sizes,
guard conditions and arbitration belong to SummitNyte.

From this directory, use the tests/ directory and guard.log under DIRECTED
from the simulator instructions. Keep the two successful graph experiments
under GRAPHS/bfs-256 and GRAPHS/bfs-2048.

~~~sh
python3 -B collect.py "$DIRECTED" "$GRAPHS" "$CHECK"
for name in probes guards graph; do
    cmp "$CHECK/$name.csv" "$name.csv" || exit 1
done
python3 -B report.py
python3 -B -m unittest discover -v
~~~

The graph collector imports the simulator driver's checked results.csv
for each size. Run that driver's extract.py on the raw logs and traces
first. Compare event hashes within a guest. Each hash covers the complete
commit stream with only the first column (clock) removed. The timed graph
interval is the half-open instruction range [firstIndex,endIndex).
The first and last *retained* clock numbers are inclusive. All cache
hint counters count whole programs and include speculative accesses.

A hint is late if an admitted demand reaches the tag lookup before
completion of the predicted fill. The term useful here refers to a first
demand after completion. Neither event proves a reduction in execution
time. All clock counts refer to simulated cycles. There is no clock
frequency or physical timing claim for this study.
