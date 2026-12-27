# Selective re-reading in Tide10

This experiment permits an ordinary load to pass an older unknown address
with no known byte overlap. A successful read needs validation. See the
[Tide10 guest and trigger tests in KryptoNyte](https://github.com/Ypologist/KryptoNyte/blob/7b5aefa3278d40a7340929da86bcfadb2c7e1dc5/tests/sim/summit/TIDE.md). Two deliberately staged
races test different mechanisms. One injects a denial at the simulator
boundary. The other checks the visible sequence of two harts in RTL.

Use the raw logs in tests/, faults/ and peer/ under RUNS/late from the
three commands in TIDE.md. Put the captured stdout of tide_peer.py next to
those directories as RUNS/late/peer.log. Use the same two verified GU100
intervals and wrapper binaries as Weave10, with SUMMIT_TIDE=1. Put each
passing complete duet result under RUNS/timed/tide-g1/1-CASE. As in the
other collectors, require a zero pass.rc only after successful completion.

~~~sh
python3 -B collect.py "$RUNS" "$IMAGES" "$OUT"
python3 -B report.py
~~~

The first command writes probes.csv, events.csv and timed.csv to a separate
directory. Compare each with its namesake here. The second checks the
published inputs and regenerates the derived table in memory.
