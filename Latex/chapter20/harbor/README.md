# What limits a shared execution cluster?

Harbor10 preserves Cove10's two round positions and restricts the integer
cluster to two complex starts. Read [the hardware and grant audit](https://github.com/Ypologist/KryptoNyte/tree/617f68c49292d3680aa2a6f8c1a78a9e73b9f4f9/tests/sim/summit)
and [the two-start test](https://github.com/Ypologist/KryptoNyte/blob/60bf0def573a6d91b2b633626cdcd9bdbf83ee67/tests/sim/summit/harbor.py).
The cumulative test tree contains both elaboration choices. Use
`census.py` to check complete grant logs and `harbor.py` for product
and divide probes on both machines. Compare the instructions within
each hart's payload to Spike. Startup polling on a second hart can vary.

* `cove.csv` and `harbor.csv` give whole-run clock and event counts for
  seven programs × two thread counts × three memory conditions per core.
  `offer42` counts clocks with four loads and two stores offered.
  `both42` requires six successes together. The longest such run is
  `longest42`. Counts at different boundaries can overlap.
* `starts.csv` records how many complex integer operations begin per
  clock. `g0` through `g4` partition the clock count. The two intervals
  are checked instruction counts per hart. `whole` includes surrounding
  code.
* `short.csv` repeats the two cold cached functional images used in
  [Rapids10](../rapids/README.md) with a fixed predictor and fusion policy.
  Each instruction count covers the whole program. Do not use these
  counts for a timed CoreMark score.

From this directory run `python3 -B report.py` to check all four files
and compare with the previous program results. Run `python3 -B report.py
--write` to regenerate the transfer table. The results are simulated
cycles. Conversion to time requires a separate clock estimate.
