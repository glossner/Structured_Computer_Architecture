# One core, two timers

## Two active harts

Follow the [one-hart lab](../intervals/README.md), with a new RUNS directory
and the single change from `--harts 1` to `--harts 2`. Both harts execute
the selected 100-iteration guest. Use the three simulator and mode
combinations for each of the two seed sets. The simulator checks the
application stream from each hart separately against Spike. The sequence
of polling instructions after the result varies with the schedule.
The independent hashes in [Confluence](../confluence/groups.csv) identify
both the input program and the image containing the two launchers.

From the directory containing this file, choose a new OUT path and run

~~~sh
set -e
python3 -B collect.py "$RUNS" "$IMAGES" "$OUT"
cmp "$OUT/harts.csv" harts.csv
cmp "$OUT/pairs.csv" pairs.csv
python3 -B report.py
python3 -B -m unittest discover -v
~~~

`harts.csv` carries the interval edges, timed conditional counts and
per-hart totals. `pairs.csv` carries aggregate timed work and elapsed
clocks as well as shared counters for the entire simulation. Divide
twice the solo clocks by the elapsed pair clocks for the speedup
over two sequential copies. Divide each hart's clocks by one solo
run for slowdown. Keep the same seed set and writer. Jain's fairness
index uses the two retired rates, with one rate per hart's own
interval. The absolute difference between end clocks is reported
separately. An equal pair of low rates can still have perfect fairness.

The grant and retirement histograms cover all clocks, including
startup and the rendezvous. Mixed clocks contain issue grants
from both harts. Speculative operations can disappear before
retirement. `noRetire` counts clocks on which neither hart retires.
The two unused-slot columns account for empty groups and the
unfilled part of nonempty groups at a shared width of ten.

The cumulative table draws the fixed, direct and cached controls
from [Confluence](../confluence/groups.csv) and the combined policy
from [Relay](../relay/groups.csv). Verify the paired hashes, timed
work and elapsed spans before comparing rates. Use the option
`--write` with the report script to regenerate both TeX tables.
